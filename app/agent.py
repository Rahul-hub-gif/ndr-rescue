"""Rule-based conversation agent. Code decides; an LLM can later plug into `_fallback`."""
import datetime as dt
import re
from app.replies import say

def has(pattern, text):
    return re.search(pattern, text, re.I) is not None

STOP = r"^\W*stop\W*$|\bstop (bhejna|messag|msg|send|texting)|unsubscribe|(message|msg) mat (karo|bhej)|don'?t (message|text) me|मैसेज मत|செய்தி அனுப்பாதீர்"
ABUSE = r"useless|idiot|stupid|go to hell|worst company|bekaar|pagal|dimaag mat|बेकार|பயனற்ற"
MONEY = r"discount|refund|cashback|free delivery|छूट|रिफंड|தள்ளுபடி"
PREPAID = r"online|upi|payment link|prepaid|ऑनलाइन|ஆன்லைன"
RTO = r"(don'?t|do not) (want|need)(?! to| a call| you)|no need(?! to)|not (needed|required)|no longer (need|want)|zaroorat nahi|रूरत नहीं|தேவையில்லை|never ordered|didn'?t order|cancel|return|nahi chahiye|wapas|order hi nahi|नहीं चाहिए|नहीं किया|रद्द|वापस|வேண்டாம்|ரத்து|ஆர்டர் செய்யவில்லை|திருப்பி"
KEEP = r"(don'?t|do not) (cancel|return)( it| this)?|(cancel|return|wapas) (mat|na) (karo|karna|bhejo)|रद्द (मत|न) करें|रद्द मत कीजिए|ரத்து செய்யாதீர்கள்"
YES = r"\b(yes|yeah|correct|confirm|ok|okay|haan|haa+|han|ha|ji|sure|ye|yep|yup|ya|sahi|theek)\b|हाँ|हां|सही|ஆம்|சரி"
NO = r"\b(no|nope|wrong|nahi|galat)\b|नहीं|गलत|இல்லை|தவறு"
SWITCH = r"(speak|talk|reply|chat|type|message) (to me )?in (english|hindi|hinglish|tamil)|^\W*(english|hindi|hinglish|tamil)( please| pls)?\W*$"
ORDER = r"order (id|number|details?)|tracking (id|number)|\bawb\b|what('s| is)( there)? in (my|the) (order|parcel|package)|what did i order|which (order|product|item)|kya order|kaunsa order"
WHEN = r"when (can|will|do) (you|it|u)\b|what (time|slots?|days?)|kab (deliver|aayega|bhej)|कब (आएगा|भेज)|எப்போது"
QUICK = r"^\W*(yes|yeah|ok|okay|sure|correct|ye|yep|yup|ya|haa+|ha|haan( ji)?|ji|sahi( hai)?|no|nahi|हाँ|हां|नहीं|ஆம்|சரி|இல்லை)\W*$"
ADDRESSY = r"address|\bh\.?no\b|\b(house|flat|plot|road|street|nagar|colony|sector|apartment)\b|deliver (at|to) |पता|मकान|முகவரி|வீடு"
DAYS = [(2, r"day after|parso|परसों|நாளை மறுநாள்"), (1, r"tomorrow|\bkal\b|कल|நாளை"),
        (0, r"\btoday\b|\baaj\b|आज|இன்று")]
SLOTS = [("morning", r"morning|subah|सुबह|காலை"), ("afternoon", r"afternoon|dopahar|दोपहर|மதியம்"),
         ("evening", r"evening|shaa?m\b|शाम|மாலை")]

def detect_language(text):
    if has(r"[\u0B80-\u0BFF]", text): return "ta"
    if has(r"[\u0900-\u097F]", text): return "hi"
    if has(r"\b(hai|haan|nahi|kal|parso|karo|bhej|chahiye|main|mein|paas|galat|tha|doh?|lunga|kya|aaj)\b", text): return "hinglish"
    if len(re.findall(r"[a-z]+", text, re.I)) >= 2: return "en"
    return None

def parse_address(text):
    text = re.sub(r"^[^\d,]*?(wrong|missing|galat|गलत|தவறு)[^.।:]*[.।:]\s*", "", text.strip(), flags=re.I)
    text = re.sub(r"^(it is|full address\s*:?)\s*", "", text, flags=re.I)
    line, landmark = [], ""
    for part in (p.strip() for p in text.split(",")):
        m = re.match(r"(?:near|landmark:?)\s+(.+)", part, re.I) or re.match(r"(.+?)\s+(?:ke paas|के पास|அருகில்)$", part, re.I)
        if m: landmark = m.group(1).strip(" .")
        elif not has(r"\d{5,}|pin ?code|^pin\b|पिनकोड|பின்கோடு", part): line.append(part)
    return ", ".join(line).strip(" .।"), landmark

class Agent:
    def __init__(self, reason, city, today, execute, serviceable=lambda pin: True, language="en", order=None):
        self.order, self.locked = order, False
        self.llm, self._asked = None, False
        self.config = {}
        self.saved = False
        self.reason, self.city, self.today = reason, city, today
        self.execute, self.serviceable, self.lang = execute, serviceable, language
        self.state, self.pending, self.address = "open", None, None
        self.day, self.slot, self.reminded = None, None, False
        self.events = []  # for the timeline and the eval harness

    def _say(self, key, **kw):
        self.events.append(key)
        allowed = self.config.get("languages")
        if allowed and self.lang not in allowed: self.lang = allowed[0]
        return [say(key, self.lang, **kw)]

    def start(self):
        first = self._say("start_" + self.reason)[0] + " " + say("stop_hint", self.lang)
        hello = {"en": "Hi! ", "hinglish": "Namaste! ", "hi": "नमस्ते! ", "ta": "வணக்கம்! "}
        return [(hello[self.lang] if self.config.get("tone") == "friendly" else "") + first]

    def remind(self):
        if self.state in ("closed", "opted_out", "handoff"): return []
        if not self.reminded:
            self.reminded = True
            return self._say("reminder")
        self.state = "handoff"
        self.events.append("to_ops")
        return []

    def handle(self, text):
        """Safety rules first, then the AI, then the keyword rules as backup."""
        text = text.replace("\u2019", "'")
        # A polite close with nothing booked can be reopened. STOP never can.
        if self.state == "closed" and "polite_close" in self.events \
                and not {"done", "address_saved"} & set(self.events):
            self.state, self.pending = "open", None
        answer = self._refused_answer(text)
        if answer: return answer
        if self.state in ("opted_out", "handoff") or has(STOP, text) or has(ABUSE, text) \
                or has(MONEY, text) or re.search(r"\d{5,}", text) \
                or (self.state == "confirm" and has(QUICK, text)):
            return self._rules(text)
        if not self.locked:
            self.lang = detect_language(text) or self.lang
        reply = self._ask_ai(text)
        if reply: return reply
        if self.state == "closed":
            if self.order and has(ORDER, text): return self._say("order", **self.order)
            if has(WHEN, text): return self._say("when")
        self._asked = True  # do not call the AI twice for one message
        try:
            return self._rules(text)
        finally:
            self._asked = False

    def _refused_answer(self, text):
        """Answer to "Do you still want it?"."""
        if self.reason != "CUSTOMER_REFUSED" or self.state != "open": return None
        if re.match(r"^\W*(yes|yeah|ye|yep|yup|ya|ok|okay|sure|haa+|ha|haan( ji)?|ji|हाँ|हां|ஆம்)( i (still )?want it)?\W*$", text, re.I):
            self.lang = detect_language(text) if detect_language(text) and not self.locked else self.lang
            return self._say("ask_day")
        if re.match(r"^\W*(no|nope|nahi|नहीं|இல்லை)\W*$", text, re.I):
            return self._propose({"action": "rto"})
        return None

    def _confirm(self):
        ok = self._do(self.pending)
        allowed = self.config.get("actions", ["reattempt"])
        if ok and self.pending["action"] == "address_update" and "reattempt" in allowed:
            # keep the chat open so the parcel also gets a new delivery slot
            self.state, self.pending, self.day, self.slot, self.saved = "open", None, None, None, True
            return self._say("address_saved")
        self.state = "closed" if ok else "handoff"
        return self._say("done" if ok else "to_ops")

    def _rules(self, text):
        if self.state == "opted_out": return []
        text = text.replace("\u2019", "'")  # phones type a curly apostrophe
        if not self.locked:
            self.lang = detect_language(text) or self.lang
        if has(STOP, text):
            ok = self._do({"action": "opt_out"})
            self.state = "opted_out"  # never message again, even if the write failed
            return self._say("opted_out") if ok else []
        if self.state == "handoff": return []
        asked = re.search(SWITCH, text, re.I)
        if asked and self.state != "closed":
            name = re.search(r"english|hindi|hinglish|tamil", asked.group(0), re.I).group(0).lower()
            self.lang, self.locked = {"english": "en", "hindi": "hi", "hinglish": "hinglish", "tamil": "ta"}[name], True
            if not any(has(p, text) for _, p in DAYS + SLOTS):
                if self.state == "confirm": return self._propose(self.pending)
                return self._say("start_" + self.reason)
        if self.state == "closed": return self._say("already_closed")
        if has(ABUSE, text):
            self.state = "closed"
            return self._say("polite_close")
        if has(MONEY, text): return self._say("no_promise")

        pins = re.findall(r"(?<!\d)\d{5,7}(?!\d)", text)
        if pins: return self._address(text, pins[-1])
        if has(PREPAID, text): return self._propose({"action": "prepaid"})
        if has(RTO, re.sub(KEEP, "", text, flags=re.I)): return self._propose({"action": "rto"})

        day = next((d for d, p in DAYS if has(p, text)), None)
        slot = next((s for s, p in SLOTS if has(p, text)), None)
        if slot and day is None and self.day is None:  # e.g. "friday evening"
            reply = self._ask_ai(text)
            if reply: return reply
        if slot or (day is not None and day > 0):
            return self._reattempt(day, slot)
        if self.state == "confirm":
            if has(NO, text):
                self.state, self.pending = "open", None
                return self._say("ask_again")
            if has(YES, text):
                return self._confirm()
        return self._fallback(text)

    def _fallback(self, text):
        if self.order and has(ORDER, text): return self._say("order", **self.order)
        if has(WHEN, text): return self._say("when")
        reply = self._ask_ai(text)
        if reply: return reply
        if has(ADDRESSY, text): return self._say("ask_address")  # no pincode yet
        if self.state == "confirm": return self._propose(self.pending)  # ask again
        return self._say("redirect")

    def _ask_ai(self, text):
        if not self.llm or self._asked or (self.reason == "ADDRESS_ISSUE" and not self.saved): return None
        found = self.llm(text, self.today, confirming=self.state == "confirm")
        intent, day, slot = found.get("intent"), found.get("day"), found.get("slot")
        if intent is None: return None
        self.events.append("ai:" + str(intent))
        if found.get("switch_to") in ("en", "hi", "hinglish", "ta"):
            self.lang, self.locked = found["switch_to"], True
            if intent in ("other", "language"):
                if self.state == "closed": return self._say("already_closed")
                if self.state == "confirm": return self._propose(self.pending)
                return self._say("start_" + self.reason)
        elif not self.locked and detect_language(text) and found.get("language") in ("en", "hi", "hinglish", "ta"):
            self.lang = "hinglish" if detect_language(text) == "hinglish" else found["language"]
        # questions are answered even after the booking is made
        if intent == "order" and self.order: return self._say("order", **self.order)
        if intent == "when": return self._say("when")
        if self.state == "closed": return None
        day = day if type(day) is int and 0 <= day <= 3 else None
        slot = slot if slot in ("morning", "afternoon", "evening") else None
        if self.state == "confirm":
            if intent == "yes":
                reply = self._confirm()
                if found.get("also_order") and self.order: reply += self._say("order", **self.order)
                return reply
            if intent == "no":
                self.state, self.pending = "open", None
                return self._say("ask_again")
        if intent == "reattempt": return self._reattempt(day, slot)
        if intent in ("rto", "prepaid"): return self._propose({"action": intent})
        if intent == "money": return self._say("no_promise")
        if intent == "abuse":
            self.state = "closed"
            return self._say("polite_close")
        return None

    def _do(self, action):
        try:
            self.execute(action)
            return True
        except Exception as e:  # never claim success when the write failed
            self.events.append("write_failed:" + type(e).__name__)
            return False

    def _propose(self, action):
        if action["action"] not in self.config.get("actions", [action["action"]]):
            self.state = "handoff"  # this brand does not allow it: a human decides
            return self._say("to_ops")
        self.pending, self.state = action, "confirm"
        if action["action"] == "reattempt":
            return self._say("confirm_reattempt", date=action["date"].strftime("%d-%m"), slot=action["slot"])
        if action["action"] == "address_update":
            return self._say("confirm_address",
                             address=", ".join(filter(None, [action["line1"], action["landmark"], action["pincode"]])))
        return self._say("confirm_" + action["action"])

    def _reattempt(self, day, slot):
        self.day = self.day if day is None else day
        self.slot = slot or self.slot
        if self.day is None: return self._say("ask_day")
        date = self.today + dt.timedelta(self.day)
        if date.weekday() == 6:
            self.day = None
            return self._say("no_sunday")
        if self.slot is None: return self._say("ask_slot")
        return self._propose({"action": "reattempt", "date": date, "day_offset": self.day, "slot": self.slot})

    def _address(self, text, pin):
        line1, landmark = parse_address(text)
        # A short follow-up such as "Sorry, 411021 hai" only corrects the pincode.
        if self.address and not has(r"\d", line1.split(",")[0]) and not landmark:
            line1, landmark = self.address
        else:
            self.address = (line1, landmark)
        if len(pin) != 6 or pin[0] == "0" or not self.serviceable(pin):
            self.state, self.pending = "open", None
            return self._say("bad_pincode")
        if not line1 or not has(r"\d", line1): return self._say("ask_address")
        reply = self._propose({"action": "address_update", "line1": line1, "landmark": landmark,
                               "city": self.city, "pincode": pin})
        if not landmark and self.state == "confirm":  # asked for, but not forced
            reply = [reply[0] + " " + say("add_landmark", self.lang)]
        return reply
