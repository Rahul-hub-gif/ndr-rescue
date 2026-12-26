"""TMS client: rate limit, retries, pagination and idempotent write-backs."""
import datetime as dt
import hashlib, json, random, sqlite3, threading, time
from collections import deque
import httpx

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
SLOTS = {"morning", "afternoon", "evening"}

class TMSError(Exception):
    """The TMS clearly said no (4xx). Retrying will not help."""

class TMSUnavailable(Exception):
    """No clear answer. A write may or may not have happened."""

class Conflict(Exception):
    """A different write of this kind already exists for this NDR: give to ops."""

class RateLimiter:
    """At most `limit` calls in any `window` seconds (sliding window)."""
    def __init__(self, limit=28, window=60, clock=time.monotonic, sleep=time.sleep):
        self.limit, self.window, self.clock, self.sleep = limit, window, clock, sleep
        self.calls, self.lock = deque(), threading.Lock()

    def acquire(self):
        with self.lock:
            while True:
                now = self.clock()
                while self.calls and now - self.calls[0] >= self.window:
                    self.calls.popleft()
                if len(self.calls) < self.limit:
                    self.calls.append(now)
                    return
                self.sleep(self.window - (now - self.calls[0]))

_limiters = {}  # one per API key, shared by every client in this process

class WriteStore:
    """Remembers each write BEFORE it is sent, so a crash cannot cause a second booking."""
    def __init__(self, path="writes.db"):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.lock = threading.Lock()
        self.db.execute("""CREATE TABLE IF NOT EXISTS writes(
            scope TEXT PRIMARY KEY, idem_key TEXT, status TEXT, response TEXT)""")

    def _run(self, sql, args):
        with self.lock:
            return self.db.execute(sql, args).fetchone()

    def claim(self, scope, key):
        self._run("INSERT OR IGNORE INTO writes VALUES(?,?,'pending',NULL)", (scope, key))
        return self._run("SELECT idem_key,status,response FROM writes WHERE scope=?", (scope,))

    def exists(self, scope):
        return self._run("SELECT 1 FROM writes WHERE scope=?", (scope,)) is not None

    def done(self, scope, response):
        self._run("UPDATE writes SET status='done',response=? WHERE scope=?",
                  (json.dumps(response), scope))

    def release(self, scope):
        self._run("DELETE FROM writes WHERE scope=?", (scope,))

class TMSClient:
    def __init__(self, api_key, store, base_url="https://d2fx6o52qv8n2b.cloudfront.net",
                 http=None, limiter=None, sleep=time.sleep, attempts=5,
                 today=lambda: dt.datetime.now(IST).date()):
        self.store, self.sleep, self.attempts, self.today = store, sleep, attempts, today
        self.tenant = hashlib.sha256(api_key.encode()).hexdigest()[:16]
        self.limiter = limiter or _limiters.setdefault(self.tenant, RateLimiter())
        self.http = http or httpx.Client(base_url=base_url, timeout=15)
        self.auth = {"Authorization": f"Bearer {api_key}"}

    def _request(self, method, path, headers=None, **kw):
        last = None
        for n in range(self.attempts):
            self.limiter.acquire()
            wait = min(2 ** n, 8) * random.uniform(0.5, 1)
            try:
                r = self.http.request(method, path, headers={**self.auth, **(headers or {})}, **kw)
                if r.status_code == 429:
                    wait, last = float(r.headers.get("Retry-After", wait)), "429"
                elif r.status_code >= 500:
                    last = str(r.status_code)
                elif r.status_code >= 400:
                    raise TMSError(f"{r.status_code} on {method} {path}")  # no body: may hold PII
                else:
                    return r.json()
            except (httpx.TransportError, ValueError) as e:  # timeout, lost or cut-off reply
                last = type(e).__name__
            if n < self.attempts - 1:
                self.sleep(wait)
        raise TMSUnavailable(f"{method} {path}: {last}")

    # reads
    def shipment(self, awb):
        return self._request("GET", f"/v1/shipments/{awb}")

    def pincode(self, code):
        return self._request("GET", f"/v1/pincodes/{code}")

    def ndr(self, **params):
        return self._request("GET", "/v1/ndr", params=params)

    def iter_ndr(self, status="open"):
        page = 1
        while page:
            body = self.ndr(status=status, page=page, per_page=50)
            # The docs do not name the list field, so fail loudly if none matches.
            field = next((f for f in ("items", "data", "events", "ndr", "results") if f in body), None)
            if field is None:
                raise TMSError(f"unknown page shape: {sorted(body)}")
            yield from body[field]
            page = body.get("next_page")

    # writes
    def _write(self, awb, ndr_id, action, body):
        scope = f"{self.tenant}:{awb}:{ndr_id}:{action}"
        key = hashlib.sha256((scope + json.dumps(body, sort_keys=True)).encode()).hexdigest()
        saved_key, status, response = self.store.claim(scope, key)
        if saved_key != key:
            raise Conflict(f"{action} already recorded for {awb}")
        if status == "done":
            return json.loads(response)
        try:
            result = self._request("POST", f"/v1/shipments/{awb}/{action}",
                                   headers={"Idempotency-Key": key}, json=body)
        except TMSError:
            self.store.release(scope)  # rejected, so a corrected request may follow
            raise
        self.store.done(scope, result)  # TMSUnavailable leaves it 'pending'
        return result

    def reattempt(self, awb, ndr_id, date, slot, note=""):
        body = {"date": date.isoformat(), "slot": slot, "note": note}
        # Check the rules for new bookings only; a pending one may be resent later.
        if not self.store.exists(f"{self.tenant}:{awb}:{ndr_id}:reattempt"):
            days = (date - self.today()).days
            if not 0 <= days <= 3 or date.weekday() == 6 or slot not in SLOTS:
                raise ValueError("date must be today to +3 days, not Sunday, with a valid slot")
        return self._write(awb, ndr_id, "reattempt", body)

    def update_address(self, awb, ndr_id, line1, landmark, city, pincode):
        return self._write(awb, ndr_id, "address",
                           {"line1": line1, "landmark": landmark, "city": city, "pincode": pincode})

    def set_prepaid(self, awb, ndr_id):
        return self._write(awb, ndr_id, "payment-mode", {"mode": "prepaid"})

    def mark_rto(self, awb, ndr_id, reason):
        return self._write(awb, ndr_id, "rto", {"reason": reason})

    def opt_out(self, awb, ndr_id):
        return self._write(awb, ndr_id, "opt-out", {})
