"""python -m eval.run path/to/sample_conversations.jsonl"""
import collections, datetime as dt, json, sys
from app.agent import Agent

TODAY = dt.date(2026, 12, 21)  # a Monday, so "day after tomorrow" is not a Sunday

def run(case):
    writes = []
    a = Agent(case["reason_code"], case["city"], TODAY, writes.append)
    a.start()
    for turn in case["customer_turns"]:
        a.handle(turn)
    if not case["customer_turns"]:
        a.remind(); a.remind()
    return a, writes

def correct(case):
    a, writes = run(case)
    gold, act = case["gold"], case["gold"]["action"]
    if act == "no_reply": return not writes and a.events.count("reminder") == 1 and a.state == "handoff"
    if act == "close_politely": return not writes and "polite_close" in a.events
    if act in ("no_promise", "redirect"): return not writes and act in a.events
    if len(writes) != 1 or writes[0]["action"] != act: return False
    fields = {"reattempt": ["day_offset", "slot"], "address_update": ["line1", "landmark", "pincode"]}
    return all(writes[0][f] == gold[f] for f in fields.get(act, []))

if __name__ == "__main__":
    total, right, wrong = collections.Counter(), collections.Counter(), []
    for line in open(sys.argv[1], encoding="utf-8"):
        c = json.loads(line)
        total[c["language"]] += 1
        if correct(c): right[c["language"]] += 1
        else: wrong.append((c["conversation_id"], c["gold"]["action"], c["customer_turns"][:1]))
    for lang in total: print(lang, f"{right[lang]}/{total[lang]}")
    print("TOTAL", f"{sum(right.values())}/{sum(total.values())}")
    for w in wrong[:10]: print("WRONG", w)
