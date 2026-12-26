import datetime as dt
import httpx, pytest
from app.tms import TMSClient, WriteStore, RateLimiter, TMSUnavailable, Conflict

FRI = dt.date(2026, 12, 25)

def make(handler, store=None, **kw):
    http = httpx.Client(base_url="http://tms", transport=httpx.MockTransport(handler))
    return TMSClient("k", store or WriteStore(":memory:"), http=http,
                     limiter=RateLimiter(1000), sleep=lambda s: None, today=lambda: FRI, **kw)

def test_lost_response_books_once():
    booked, calls = set(), []
    def tms(req):
        calls.append(1)
        booked.add(req.headers["Idempotency-Key"])
        if len(calls) == 1:
            raise httpx.ReadTimeout("lost")
        return httpx.Response(200, json={"ok": True})
    c = make(tms)
    for _ in range(2):
        assert c.reattempt("A", "N", FRI + dt.timedelta(1), "morning") == {"ok": True}
    assert len(booked) == 1 and len(calls) == 2

def test_outage_then_resend_reuses_key():
    keys, up = [], []
    def tms(req):
        keys.append(req.headers["Idempotency-Key"])
        return httpx.Response(200, json={}) if up else httpx.Response(500)
    c = make(tms, attempts=2)
    with pytest.raises(TMSUnavailable):
        c.mark_rto("A", "N", "refused")
    up.append(1)
    c.mark_rto("A", "N", "refused")
    assert len(set(keys)) == 1

def test_second_different_slot_is_blocked():
    c = make(lambda r: httpx.Response(200, json={}))
    c.reattempt("A", "N", FRI, "morning")
    with pytest.raises(Conflict):
        c.reattempt("A", "N", FRI, "evening")

def test_sunday_rejected():
    with pytest.raises(ValueError):
        make(lambda r: httpx.Response(200)).reattempt("A", "N", dt.date(2026, 12, 27), "morning")

def test_pagination():
    def tms(req):
        p = int(req.url.params["page"])
        return httpx.Response(200, json={"items": [p], "next_page": p + 1 if p < 3 else None})
    assert list(make(tms).iter_ndr()) == [1, 2, 3]

def test_rate_limit_waits():
    now = [0]
    def sleep(s): now[0] += s
    lim = RateLimiter(2, 60, clock=lambda: now[0], sleep=sleep)
    for _ in range(3):
        lim.acquire()
    assert now[0] == 60
