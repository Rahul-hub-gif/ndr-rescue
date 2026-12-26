import datetime as dt
import httpx
from fastapi.testclient import TestClient
from app.main import create_app
from app.service import Service
from app.tms import TMSClient, WriteStore, RateLimiter

MON = dt.date(2026, 12, 21)

def test_eval_hooks_write_once_and_survive_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("EVAL_HOOKS", "1")
    posts, store = [], WriteStore(":memory:")
    def tms(req):
        if req.method == "POST":
            posts.append(req.url.path); return httpx.Response(200, json={"ok": True})
        return httpx.Response(200, json={"items": [{"ndr_id": "N1", "awb": "A1",
            "reason_code": "CUSTOMER_NOT_REACHABLE", "customer": {}, "address": {"city": "Pune"}}]})
    def factory(key):
        http = httpx.Client(base_url="http://tms", transport=httpx.MockTransport(tms))
        return TMSClient(key, store, http=http, limiter=RateLimiter(1000), today=lambda: MON)
    def client():
        return TestClient(create_app(Service(str(tmp_path / "a.db"), "s", factory, today=lambda: MON)))
    c = client()
    cid = c.post("/api/eval/conversations", json={"awb": "A1", "tms_api_key": "k"}).json()["conversation_id"]
    url = f"/api/eval/conversations/{cid}/messages"
    c.post(url, json={"text": "kal subah"})
    assert posts == []
    c = client()  # restart between the two messages
    assert "Ho gaya" in c.post(url, json={"text": "haan"}).json()["messages"][0]["text"]
    c.post(url, json={"text": "haan"})
    assert posts == ["/v1/shipments/A1/reattempt"]

def test_ops_takeover_and_password(tmp_path, monkeypatch):
    monkeypatch.setenv("OPS_PASSWORD", "pw")
    store = WriteStore(":memory:")
    def tms(req):
        return httpx.Response(200, json={"items": [{"ndr_id": "N1", "awb": "A1", "reason_code": "CUSTOMER_REFUSED",
            "customer": {"phone": "9000000000"}, "address": {"city": "Pune"}}], "next_page": None})
    factory = lambda k: TMSClient(k, store, limiter=RateLimiter(1000),
        http=httpx.Client(base_url="http://tms", transport=httpx.MockTransport(tms)))
    service = Service(str(tmp_path / "a.db"), "s", factory)
    c = TestClient(create_app(service))
    assert c.get("/api/ops/conversations").status_code == 401
    assert service.pull("k") == 1 and service.pull("k") == 0
    auth = ("ops", "pw")
    cid = c.get("/api/ops/conversations", auth=auth).json()["items"][0]["id"]
    c.post(f"/api/ops/conversations/{cid}/takeover", auth=auth)
    assert c.post(f"/api/conversations/{cid}/messages", json={"text": "hello there"}).json()["messages"] == []
    assert c.post(f"/api/ops/conversations/{cid}/messages", json={"text": "Hi"}, auth=auth).status_code == 200
    c.post(f"/api/conversations/{cid}/messages", json={"text": "STOP"})
    assert c.post(f"/api/ops/conversations/{cid}/messages", json={"text": "Hi"}, auth=auth).status_code == 409
    assert c.get("/api/ops/conversations", auth=auth).json()["metrics"]["contacted"] == 1
