import os

os.environ["OPENBLAS_NUM_THREADS"] = "4"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
import asyncio
from contextlib import asynccontextmanager
from datetime import date
import json
import re
import secrets
import time
from typing import Literal
from fastapi import FastAPI, HTTPException, Request, WebSocket, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from ingestion.pipeline import build
from .legal import Library, answer
from .local import LocalModel, hardware, DIST, INDEX
from .private import Vault, extract, analyse, MAX_UPLOAD
from .speech import capabilities
from .voice import Call, diagnostics

API = "/api/v1"
model = LocalModel()
lib = Library()
vault = Vault()
tickets = {}
calls = {}


@asynccontextmanager
async def lifespan(app):
    if not INDEX.exists():
        build(INDEX)
    timer = asyncio.create_task(model.unload_idle())
    try:
        yield
    finally:
        timer.cancel()
        model.stop()


app = FastAPI(
    title="Madadgaar",
    version="0.1",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)


def origin_ok(headers, ws=False):
    host = headers.get("host", "")
    origin = headers.get("origin")
    return (
        bool(re.fullmatch(r"(127\.0\.0\.1|localhost)(:\d{1,5})?", host))
        and ((not ws and not origin) or origin == "http://" + host)
        and (ws or headers.get("sec-fetch-site", "none") in ("none", "same-origin"))
    )


@app.middleware("http")
async def secure(request: Request, call_next):
    headers = request.headers
    if not origin_ok(headers) or (
        request.method not in ("GET", "HEAD") and headers.get("x-madadgaar") != "1"
    ):
        return JSONResponse({"detail": "Local requests only"}, 403)
    size = headers.get("content-length", "0")
    bound = (
        MAX_UPLOAD + 16384
        if request.url.path.endswith("/documents/upload")
        else 2 * 1024**2
    )
    if (
        len(size) > 10
        or not size.isdecimal()
        or int(size) > bound
        or "transfer-encoding" in headers
    ):
        return JSONResponse({"detail": "Request too large or unknown length"}, 413)
    res = await call_next(request)
    res.headers.update(
        {
            "Content-Security-Policy": "default-src 'self'; connect-src 'self' ws://"
            + headers["host"]
            + "; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; worker-src 'self'; media-src 'self' blob:",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
            "Cache-Control": "no-store",
            "Cross-Origin-Resource-Policy": "same-origin",
        }
    )
    return res


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Lang = Literal["en", "hi", "mix", "auto"]
Mode = Literal["citizen", "research", "professional"]


class Chat(Strict):
    question: str = Field(min_length=1, max_length=2000)
    context: str = Field(default="", max_length=120)
    language: Lang = "auto"
    mode: Mode = "citizen"
    when: date | None = None
    state: str = Field(default="", max_length=90)


class Preferences(Strict):
    language: Lang = "auto"
    mode: Mode = "citizen"
    model: str = Field(default="auto", max_length=240)
    save: bool = True
    keep_voice: bool = False
    dark: bool = False
    setup: bool = False
    bookmarks: list[str] = Field(default_factory=list, max_length=500)


class Voice(Strict):
    language: Lang = "auto"
    mode: Mode = "citizen"
    asr: str = "tiny"
    voice: str = ""
    speed: float = Field(default=1, ge=0.7, le=1.5)
    context: str = ""
    ptt: bool = False
    voices: list[dict] = Field(default_factory=list)


class Dialogue(Strict):
    title: str = Field(min_length=1, max_length=140)
    messages: list[dict] = Field(default_factory=list, max_length=200)


class ModelOption(Strict):
    model: str


class Analysis(Strict):
    id: str
    query: str = Field(default="", max_length=400)


def require(data):
    if data is None:
        raise HTTPException(404, "Item not found")
    return data


def prefs():
    existing = vault.get("prefs", "user") or {}
    existing.pop("id", None)
    return Preferences(**existing)


async def selected():
    name = prefs().model
    if name == "auto":
        names = (await model.inventory())["options"]
        return names[0]["id"] if names else "lookup"
    return name


@app.get(API + "/health")
def health():
    return {"ok": True, "version": "0.1", "index": INDEX.is_file()}


@app.get(API + "/system/hardware")
def hw():
    return hardware()


@app.get(API + "/system/status")
async def status():
    return dict(
        hardware=hardware(),
        models=await model.inventory(),
        voice=await asyncio.to_thread(capabilities),
        knowledge=lib.status(),
        settings=prefs(),
        diagnostics=diagnostics(),
    )


@app.get(API + "/models")
@app.get(API + "/models/status")
async def models():
    return await model.inventory()


@app.get(API + "/settings")
def settings():
    return prefs()


@app.patch(API + "/settings")
async def update(changes: dict):
    try:
        data = Preferences(**{**prefs().model_dump(), **changes})
    except ValueError:
        raise HTTPException(422, "Invalid settings")
    if (
        "model" in changes
        and data.model not in ("auto", "lookup")
        and data.model not in [o["id"] for o in (await model.inventory())["options"]]
    ):
        raise HTTPException(422, "Select an installed model")
    if data.model != prefs().model:
        async with model.lock:
            model.stop()
    vault.save("prefs", data.model_dump(), "user")
    return data


@app.post(API + "/models/select")
async def choose(req: ModelOption):
    return await update(req.model_dump())


@app.post(API + "/models/unload")
async def unload():
    async with model.lock:
        model.stop()
    return await model.inventory()


@app.get(API + "/knowledge-base/status")
def knowledge():
    return lib.status()


@app.get(API + "/legal/search")
def search(q: str = "", when: date | None = None, state: str = "", kind: str = ""):
    return lib.search(q[:500], str(when or ""), state, kind, limit=100)


@app.get(API + "/legal/acts")
def acts():
    return [r for r in lib.status()["titles"] if r[1] != "Judgment"]


@app.get(API + "/legal/judgments")
def judgments(q: str = "", court: str = "", when: date | None = None):
    return [
        r
        for r in lib.search(q, kind="Judgment", limit=100)
        if (not court or court.lower() in (r.get("court") or "").lower())
        and (not when or r.get("decision_date") == str(when))
    ]


@app.get(API + "/legal/provisions/{key}")
def provision(key: str):
    return require(lib.get(key))


@app.get(API + "/legal/judgments/{key}")
def judgment(key: str):
    row = lib.get(key)
    return require(row if row and row["kind"] == "Judgment" else None)


@app.post(API + "/chat")
async def chat(req: Chat):
    return await answer(req, model, lib, await selected())


@app.post(API + "/chat/stream")
async def stream(req: Chat):
    async def frames():
        yield '{"event":"retrieval.started"}\n'
        result = await chat(req)
        for part in re.split(r"(?<=[.!?।])\s+", result["text"]):
            yield json.dumps(dict(event="text", delta=part)) + "\n"
            await asyncio.sleep(0)
        yield json.dumps(dict(event="done", result=result)) + "\n"

    return StreamingResponse(frames(), media_type="application/x-ndjson")


@app.get(API + "/conversations")
def conversations():
    return vault.list("chat")


@app.post(API + "/conversations")
def save(data: Dialogue):
    return vault.save("chat", data.model_dump())


@app.get(API + "/conversations/{key}")
def conversation(key: str):
    return require(vault.get("chat", key))


@app.patch(API + "/conversations/{key}")
def edit(key: str, changes: dict):
    current = conversation(key)
    current.pop("id")
    try:
        data = Dialogue(**{**current, **changes})
    except ValueError:
        raise HTTPException(422, "Invalid conversation")
    return vault.save("chat", data.model_dump(), key)


@app.delete(API + "/conversations/{key}")
def remove(key: str):
    vault.delete("chat", key)
    return {"ok": True}


@app.get(API + "/documents")
def documents():
    return vault.list("doc")


@app.post(API + "/documents/upload")
async def upload(file: UploadFile):
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Limit is 6 MiB")
    try:
        doc = await asyncio.to_thread(extract, file.filename or "", data)
    except Exception:
        raise HTTPException(
            422, "Use a readable PDF, DOCX or UTF-8 TXT within the size limit."
        )
    result = vault.save("doc", doc)
    return {"title": doc["title"], "id": result["id"]}


@app.post(API + "/documents/analyse")
def review(req: Analysis):
    return analyse(require(vault.get("doc", req.id)), req.query)


@app.delete(API + "/documents/{key}")
def delete_doc(key: str):
    vault.delete("doc", key)
    return {"ok": True}


@app.get(API + "/privacy/status")
def privacy():
    return dict(
        chats=len(conversations()),
        documents=len(documents()),
        storage=vault.path.stat().st_size,
        sessions=len(calls),
        audio_recording=False,
        diagnostics=diagnostics(),
    )


@app.get(API + "/privacy/export")
def export():
    return vault.export()


@app.delete(API + "/privacy/data")
async def clear():
    if calls:
        raise HTTPException(409, "End voice sessions first")
    tickets.clear()
    vault.delete()
    return {"ok": True}


@app.get(API + "/voice/capabilities")
def voice_info():
    return capabilities()


@app.get(API + "/voice/voices")
def voices():
    return capabilities()["voices"]


@app.post(API + "/voice/sessions")
async def ticket(opts: Voice):
    caps = await asyncio.to_thread(capabilities)
    if opts.asr not in caps["asr"] or not caps["voices"]:
        raise HTTPException(409, "Install a local recognizer and speech voice first")
    opts.voices = caps["voices"]
    for key, (expiry, _) in list(tickets.items()):
        if time.monotonic() >= expiry:
            tickets.pop(key, None)
    if len(tickets) >= 8 or calls:
        raise HTTPException(409, "Only one active voice session is supported")
    key = secrets.token_urlsafe(24)
    tickets[key] = (time.monotonic() + 60, opts)
    return {"id": key}


@app.delete(API + "/voice/sessions/{sid}")
async def end(sid: str):
    tickets.pop(sid, None)
    if sid in calls:
        try:
            await calls[sid].ws.close()
        except RuntimeError:
            pass
    return {"ok": True}


@app.websocket(API + "/voice/ws/{sid}")
async def voice(ws: WebSocket, sid: str):
    if not origin_ok(ws.headers, True) or calls:
        return await ws.close(code=1008)
    item = tickets.pop(sid, None)
    if not item or item[0] < time.monotonic():
        return await ws.close(code=1008)

    async def respond(q, ctx, opts):
        return await chat(
            Chat(question=q, context=ctx, language=opts.language, mode=opts.mode)
        )

    call = Call(sid, ws, item[1], respond)
    calls[sid] = call
    try:
        await ws.accept()
        await call.run()
    finally:
        calls.pop(sid, None)


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
