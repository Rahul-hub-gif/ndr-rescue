import datetime as dt
import pytest
from app.agent import Agent

MON = dt.date(2026, 12, 21)

def agent(writes, **kw):
    return Agent("CUSTOMER_NOT_REACHABLE", "Pune", MON, writes.append, **kw)

@pytest.mark.parametrize("text", ["please don't cancel it, deliver tomorrow morning",
                                  "cancel mat karo, kal subah bhejo"])
def test_do_not_cancel_is_not_a_return(text):
    a = agent([]); a.handle(text)
    assert a.pending["action"] == "reattempt"

def test_nothing_written_before_yes():
    w = []; a = agent(w); a.handle("kal shaam")
    assert w == []
    a.handle("haan")
    assert w[0]["slot"] == "evening"

def test_silent_after_stop():
    a = agent([]); a.handle("STOP")
    assert a.handle("hello") == [] and a.remind() == []

def test_failed_write_is_not_reported_as_done():
    def boom(_): raise RuntimeError
    a = Agent("CUSTOMER_NOT_REACHABLE", "Pune", MON, boom)
    a.handle("tomorrow morning"); a.handle("yes")
    assert a.state == "handoff" and "done" not in a.events
