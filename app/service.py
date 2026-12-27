"""Connects the agent to the TMS and saves every conversation."""
import datetime as dt
import base64, hashlib, hmac, json, statistics, sqlite3, threading, time, uuid
from collections import defaultdict
from cryptography.fernet import Fernet
from app.llm import understand
import pathlib, re
BRANDS = json.loads(pathlib.Path(__file__).with_name("brands.json").read_text())
PHONE = r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"
from app.agent import Agent, STOP, has
from app.replies import LANGS
from app.tms import IST, TMSClient, TMSError

class OptedOut(Exception):
    pass

FIELDS = ("state", "pending", "address", "day", "slot", "reminded", "lang", "events", "locked", "saved")

class Service:
    def __init__(self, db_path, secret, tms_factory, today=lambda: dt.datetime.now(IST).date()):
        self.db = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY, awb TEXT, ndr_id TEXT,
            key_enc BLOB, data TEXT, replied INTEGER DEFAULT 0, updated REAL, reason TEXT, lang TEXT,
            status TEXT DEFAULT 'open', outcome TEXT, takeover INTEGER DEFAULT 0, created REAL, resolved_at REAL);
          CREATE TABLE IF NOT EXISTS optouts(phone TEXT PRIMARY KEY);
          CREATE TABLE IF NOT EXISTS timeline(n INTEGER PRIMARY KEY, conv TEXT, at REAL, kind TEXT, text TEXT);""")
        self.fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()))
        self.tms_factory, self.today = tms_factory, today
        self.secret = secret.encode()
        self.db_lock, self.locks = threading.Lock(), defaultdict(threading.Lock)

    def q(self, sql, *args):
        with self.db_lock:
            return self.db.execute(sql, args).fetchall()

    def log(self, cid, kind, text):
        self.q("INSERT INTO timeline(conv,at,kind,text) VALUES(?,?,?,?)", cid, time.time(), kind, text)

    def messages(self, cid):
        return [{"from": k, "text": t} for k, t in self.q(
            "SELECT kind,text FROM timeline WHERE conv=? AND kind IN ('agent','customer') ORDER BY n", cid)]

    def _agent(self, tms, cid, awb, ndr_id, info):
        def execute(action):
            kind = action["action"]
            # Remember STOP locally first, so a TMS outage cannot lose it.
            if kind == "opt_out" and info.get("phone"):
                self.q("INSERT OR IGNORE INTO optouts VALUES(?)", info["phone"])
            try:
                if kind == "reattempt":
                    tms.reattempt(awb, ndr_id, action["date"], action["slot"])
                elif kind == "address_update":
                    try:  # keep the previous address for ops; never block the update
                        before = tms.shipment(awb)["address"]
                        self.log(cid, "old_address", ", ".join(str(v) for v in before.values() if v))
                    except Exception as e:
                        self.log(cid, "old_address", "could not be read: " + type(e).__name__)
                    tms.update_address(awb, ndr_id, action["line1"], action["landmark"],
                                       action["city"], action["pincode"])
                elif kind == "prepaid": tms.set_prepaid(awb, ndr_id)
                elif kind == "rto": tms.mark_rto(awb, ndr_id, "customer confirmed")
                else: tms.opt_out(awb, ndr_id)
            except Exception as e:
                self.log(cid, "write_failed", f"{kind}: {type(e).__name__}")
                raise
            self.log(cid, "write", kind)
            if kind == "address_update":
                self.q("UPDATE conversations SET resolved_at=COALESCE(resolved_at,?) WHERE id=?", time.time(), cid)
            self.q("UPDATE conversations SET outcome=? WHERE id=?", kind, cid)

        def serviceable(pin):
            try:
                body = tms.pincode(pin)
            except TMSError:
                return False
            # Response shape is unconfirmed: check with scripts/smoke.py.
            return body.get("serviceable", True) is not False

        agent = Agent(info["reason"], info["city"], self.today(), execute, serviceable, info["lang"], info.get("order"))
        hidden = json.loads(self.fernet.decrypt(info["private"].encode())) if info.get("private") else []

        def safe_understand(text, today, **kw):
            for value in hidden:  # this customer's name and address never reach the AI
                text = re.sub(re.escape(value), "[PRIVATE]", text, flags=re.I)
            return understand(text, today, **kw)

        agent.llm = safe_understand
        agent.config = BRANDS.get(info.get("order", {}).get("brand"), BRANDS["default"])
        return agent

    def _save(self, cid, agent, info):
        data = {f: getattr(agent, f) for f in FIELDS}
        if data["pending"] and "date" in data["pending"]:
            data["pending"] = {**data["pending"], "date": data["pending"]["date"].isoformat()}
        self.q("UPDATE conversations SET data=?,updated=? WHERE id=?",
               json.dumps({"info": info, "agent": data}), time.time(), cid)
        resolved = time.time() if agent.state in ("closed", "opted_out") else None
        self.q("UPDATE conversations SET status=?,lang=?,resolved_at=COALESCE(resolved_at,?) WHERE id=?",
               agent.state, agent.lang, resolved, cid)

    def _load(self, cid):
        rows = self.q("SELECT awb,ndr_id,key_enc,data FROM conversations WHERE id=?", cid)
        if not rows: raise KeyError(cid)
        awb, ndr_id, key_enc, raw = rows[0]
        saved = json.loads(raw)
        tms = self.tms_factory(self.fernet.decrypt(key_enc).decode())
        agent = self._agent(tms, cid, awb, ndr_id, saved["info"])
        for f, v in saved["agent"].items(): setattr(agent, f, v)
        if agent.pending and "date" in agent.pending:
            agent.pending["date"] = dt.date.fromisoformat(agent.pending["date"])
        return agent, saved["info"]

    def start(self, awb, api_key):
        tms = self.tms_factory(api_key)
        page = tms.ndr(awb=awb)
        # Accept a single event or a list: the exact shape is unconfirmed.
        found = next((page[f] for f in ("items", "data", "events", "ndr", "results") if f in page), page)
        if isinstance(found, list):
            found = found[0] if found else None
        if not found or "reason_code" not in found: raise KeyError(awb)
        lang = found.get("customer", {}).get("preferred_language")
        info = {"reason": found["reason_code"], "city": found["address"]["city"],
                "lang": lang if lang in LANGS else "en"}
        phone = found.get("customer", {}).get("phone")
        if phone:  # store only a keyed hash, never the number
            info["phone"] = hmac.new(self.secret, phone.encode(), hashlib.sha256).hexdigest()
            if self.q("SELECT 1 FROM optouts WHERE phone=?", info["phone"]):
                raise OptedOut(awb)
        info["order"] = {"awb": awb, "brand": found.get("brand", "-"), "amount": found.get("cod_amount", "-"),
                         "items": ", ".join(f"{i.get('qty', 1)} x {i.get('name', 'item')}" for i in found.get("items", [])) or "-"}
        name = found.get("customer", {}).get("name") or ""
        hidden = [v for v in name.split() + [found.get("address", {}).get("line1")] if v and len(v) > 2]
        info["private"] = self.fernet.encrypt(json.dumps(hidden).encode()).decode()
        cid = uuid.uuid4().hex
        self.q("INSERT INTO conversations(id,awb,ndr_id,key_enc) VALUES(?,?,?,?)",
               cid, awb, found["ndr_id"], self.fernet.encrypt(api_key.encode()))
        agent = self._agent(tms, cid, awb, found["ndr_id"], info)
        replies = agent.start()
        for r in replies: self.log(cid, "agent", r)
        self.q("UPDATE conversations SET reason=?,created=? WHERE id=?", info["reason"], time.time(), cid)
        self._save(cid, agent, info)
        return cid, replies

    def receive(self, cid, text):
        with self.locks[cid]:
            agent, info = self._load(cid)
            self.log(cid, "customer", re.sub(PHONE, "[phone]", text))
            taken = self.q("SELECT takeover FROM conversations WHERE id=?", cid)[0][0]
            # During takeover the agent stays silent, but STOP must still work.
            replies = [] if taken and not has(STOP, text) else agent.handle(text)
            for r in replies: self.log(cid, "agent", r)
            self.q("UPDATE conversations SET replied=1 WHERE id=?", cid)
            self._save(cid, agent, info)
            return replies

    def send_reminders(self, after_seconds):
        """One reminder, then hand to ops. Only for customers who never replied."""
        due = self.q("SELECT id FROM conversations WHERE replied=0 AND takeover=0 AND updated<?", time.time() - after_seconds)
        for (cid,) in due:
            with self.locks[cid]:
                agent, info = self._load(cid)
                if agent.state != "open": continue
                for r in agent.remind(): self.log(cid, "agent", r)
                if agent.state == "handoff": self.log(cid, "handoff", "no reply")
                self._save(cid, agent, info)

    # ops console
    def listing(self, status="", reason="", lang=""):
        cols = ("id", "awb", "reason", "lang", "status", "outcome", "takeover")
        rows = self.q(f"""SELECT {",".join(cols)} FROM conversations WHERE (?='' OR status=?)
            AND (?='' OR reason=?) AND (?='' OR lang=?) ORDER BY created DESC LIMIT 200""",
            status, status, reason, reason, lang, lang)
        return [dict(zip(cols, r)) for r in rows]

    def metrics(self):
        rows = self.q("SELECT outcome,replied,created,resolved_at FROM conversations")
        rescued = sum(o in ("reattempt", "address_update", "prepaid") for o, *_ in rows)
        times = [(end - start) / 60 for _, _, start, end in rows if end]
        return {"contacted": len(rows), "replied": sum(r[1] for r in rows), "resolved": len(times),
                "rescued_pct": round(100 * rescued / len(rows), 1) if rows else 0,
                "median_minutes_to_resolve": round(statistics.median(times), 1) if times else None}

    def timeline(self, cid):
        return [{"at": a, "kind": k, "text": t} for a, k, t in
                self.q("SELECT at,kind,text FROM timeline WHERE conv=? ORDER BY n", cid)]

    def takeover(self, cid, on):
        with self.locks[cid]:
            self.q("UPDATE conversations SET takeover=? WHERE id=?", int(on), cid)
            self.log(cid, "ops", "took over" if on else "handed back")

    def ops_send(self, cid, text):
        with self.locks[cid]:
            row = self.q("SELECT status,takeover FROM conversations WHERE id=?", cid)
            if not row or row[0][0] == "opted_out" or not row[0][1]:
                raise ValueError("take over first; opted-out customers cannot be messaged")
            self.log(cid, "agent", text)

    def pull(self, api_key, limit=5):
        """Polling: start conversations for open NDRs not seen yet."""
        seen = {r[0] for r in self.q("SELECT ndr_id FROM conversations")}
        started = 0
        for event in self.tms_factory(api_key).iter_ndr():
            if started >= limit: break
            if event["ndr_id"] in seen: continue
            try:
                self.start(event["awb"], api_key)
                started += 1
            except (OptedOut, KeyError):
                continue
        return started
