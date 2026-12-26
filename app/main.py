"""Run: uvicorn app.main:create_app --factory"""
import asyncio, contextlib, logging, os, pathlib, secrets
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from app.service import OptedOut, Service
from app.tms import TMSClient, TMSError, TMSUnavailable, WriteStore

class Start(BaseModel):
    awb: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")  # it goes into a TMS URL
    tms_api_key: str

class Message(BaseModel):
    text: str = Field(min_length=1, max_length=1000)

def create_app(service=None):
    if service is None:
        path = os.environ.get("DATA_DIR", ".")
        store = WriteStore(f"{path}/writes.db")
        service = Service(f"{path}/app.db", os.environ["SECRET_KEY"], lambda key: TMSClient(key, store))
    wait = float(os.environ.get("REMINDER_AFTER_MINUTES", "60")) * 60

    async def reminders():
        while True:
            await asyncio.sleep(60)
            try:
                await asyncio.to_thread(service.send_reminders, wait)
                if os.environ.get("AUTO_POLL") == "1":
                    await asyncio.to_thread(service.pull, os.environ["TMS_KEY"])
            except Exception as e:
                logging.error("reminder run failed: %s", type(e).__name__)

    @contextlib.asynccontextmanager
    async def lifespan(_):
        task = asyncio.create_task(reminders())
        yield
        task.cancel()

    app = FastAPI(lifespan=lifespan)

    def reply(replies):
        return [{"text": r} for r in replies]

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/chat/{cid}", response_class=HTMLResponse)
    def chat(cid: str):
        return pathlib.Path(__file__).with_name("chat.html").read_text()

    @app.get("/api/conversations/{cid}/messages")
    def history(cid: str):
        return {"messages": service.messages(cid)}

    def receive(cid: str, m: Message):
        try:
            return {"messages": reply(service.receive(cid, m.text))}
        except KeyError:
            raise HTTPException(404, "unknown conversation")

    app.post("/api/conversations/{cid}/messages")(receive)

    if os.environ.get("EVAL_HOOKS") == "1":
        @app.post("/api/eval/conversations")
        def start(body: Start):
            try:
                cid, replies = service.start(body.awb, body.tms_api_key)
            except KeyError:
                raise HTTPException(404, "no NDR for that AWB")
            except OptedOut:
                raise HTTPException(409, "customer opted out")
            except TMSUnavailable:
                raise HTTPException(503, "TMS unavailable, try again")
            except TMSError:
                raise HTTPException(400, "TMS rejected the request")
            return {"conversation_id": cid, "messages": reply(replies)}

        app.post("/api/eval/conversations/{cid}/messages")(receive)

    basic = HTTPBasic()
    def ops(c: HTTPBasicCredentials = Depends(basic)):
        password = os.environ.get("OPS_PASSWORD", "")
        if not password or not secrets.compare_digest(c.password.encode(), password.encode()):
            raise HTTPException(401, "wrong password", {"WWW-Authenticate": "Basic"})

    guard = [Depends(ops)]

    @app.get("/ops", response_class=HTMLResponse, dependencies=guard)
    def console():
        return pathlib.Path(__file__).with_name("ops.html").read_text()

    @app.get("/api/ops/conversations", dependencies=guard)
    def listing(status: str = "", reason: str = "", lang: str = ""):
        return {"metrics": service.metrics(), "items": service.listing(status, reason, lang)}

    @app.get("/api/ops/conversations/{cid}", dependencies=guard)
    def timeline(cid: str):
        return service.timeline(cid)

    @app.post("/api/ops/conversations/{cid}/takeover", dependencies=guard)
    def takeover(cid: str, on: bool = True):
        service.takeover(cid, on)

    @app.post("/api/ops/conversations/{cid}/messages", dependencies=guard)
    def send(cid: str, m: Message):
        try:
            service.ops_send(cid, m.text)
        except ValueError as e:
            raise HTTPException(409, str(e))

    @app.post("/api/ops/pull", dependencies=guard)
    def pull():
        try:
            return {"started": service.pull(os.environ["TMS_KEY"])}
        except KeyError:
            raise HTTPException(400, "TMS_KEY is not set")
        except (TMSError, TMSUnavailable):
            raise HTTPException(503, "TMS call failed")
    return app
