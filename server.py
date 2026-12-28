import asyncio
import json
import secrets
import sqlite3
import time
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from engines import SERVICES, MODELS, prepare, proxy_url, search

HOST = "127.0.0.1"
PORT = 17653
BASE = f"http://{HOST}:{PORT}"
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
DB = DATA / "history.sqlite"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
pool = asyncio.Semaphore(3)
single = {k: asyncio.Lock() for k in SERVICES}
running = {}
generation = 0
stop_token = secrets.token_urlsafe()
shutdown = asyncio.Event()
MAX = 25 * 1024 * 1024


@app.middleware("http")
async def local_only(req: Request, call_next):
    if req.headers.get("host") != BASE[7:] or req.headers.get("origin", BASE) != BASE:
        return Response(status_code=403)
    if req.method != "GET" and req.headers.get("X-Detective") != "1":
        return Response(status_code=403)
    if int(req.headers.get("content-length", "0")) > MAX:
        return Response(status_code=413)
    res = await call_next(req)
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob: https:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        }
    )
    return res


@app.get("/api/info")
async def info():
    return dict(
        app="Image Detective",
        test=DB.name == "acceptance.sqlite",
        services={k: v[:2] for k, v in SERVICES.items()},
        models=MODELS,
    )


@app.post("/api/stop")
async def stop(req: Request):
    if not secrets.compare_digest(req.headers.get("X-Stop", ""), stop_token):
        raise HTTPException(403)
    for task in list(running.values()):
        task.cancel()
    shutdown.set()
    return {"stopping": True}


def history(action, record=None):
    conn = sqlite3.connect(DB)
    try:
        with conn:
            conn.execute("PRAGMA secure_delete=ON")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS searches(id INTEGER PRIMARY KEY, stamp INTEGER, result TEXT)"
            )
            if action == "clear":
                conn.execute("DELETE FROM searches")
            if action == "add":
                conn.execute(
                    "INSERT INTO searches(stamp,result) VALUES (?,?)",
                    (int(time.time()), json.dumps(record, ensure_ascii=False)),
                )
                conn.execute(
                    "DELETE FROM searches WHERE id NOT IN (SELECT id FROM searches ORDER BY id DESC LIMIT 40)"
                )
            if action == "read":
                return [
                    dict(id=i, time=t, results=json.loads(r))
                    for i, t, r in conn.execute(
                        "SELECT * FROM searches ORDER BY id DESC"
                    )
                ]
    finally:
        conn.close()


@app.get("/api/history")
async def read_history():
    return history("read")


@app.delete("/api/history")
async def clear():
    global generation
    generation += 1
    history("clear")
    return {}


async def image_data(req, preview=False):
    raw = bytearray()
    async for chunk in req.stream():
        raw.extend(chunk)
        if len(raw) > MAX:
            raise HTTPException(413)
    try:
        return await asyncio.to_thread(prepare, bytes(raw), preview)
    except Exception:
        raise HTTPException(422, "无法读取图片")


@app.post("/api/preview")
async def preview(req: Request):
    return Response(await image_data(req, True), media_type="image/png")


class Options(BaseModel):
    engines: dict[str, int] = Field(min_length=1, max_length=10)
    proxy: str = Field(max_length=256)
    model: str
    save: bool = False


@app.post("/api/search/{uid}")
async def start(uid: UUID, req: Request):
    try:
        opt = Options.model_validate_json(req.headers.get("X-Options", ""))
        proxy_url(opt.proxy)
        if opt.model not in MODELS or any(
            k not in SERVICES or not 5 <= v <= 120 for k, v in opt.engines.items()
        ):
            raise ValueError()
    except (ValueError, ValidationError):
        raise HTTPException(422)
    data = await image_data(req)
    if len(running) > 40 or any((uid, k) in running for k in opt.engines):
        raise HTTPException(409)
    queue = asyncio.Queue()
    tasks = {}
    rev = generation

    async def worker(k, timeout):
        async with single[k], pool:
            await queue.put(dict(key=k, status="running", rows=[]))
            return await search(k, data, opt.model, opt.proxy, timeout)

    def done(k, t):
        running.pop((uid, k), None)
        if t.cancelled():
            row = dict(key=k, status="cancel", rows=[])
        elif t.exception():
            row = dict(key=k, status="api", note="本地执行失败", rows=[])
        else:
            row = t.result()
        queue.put_nowait(row)

    async def events():
        results = []
        try:
            for k, v in opt.engines.items():
                task = asyncio.create_task(worker(k, v))
                tasks[k] = running[(uid, k)] = task
                task.add_done_callback(lambda t, key=k: done(key, t))
            while len(results) < len(tasks):
                try:
                    row = await asyncio.wait_for(queue.get(), 10)
                except TimeoutError:
                    yield ": ping\n\n"
                    continue
                if row["status"] != "running":
                    results.append(row)
                yield "data: " + json.dumps(row, ensure_ascii=False) + "\n\n"
            if opt.save and generation == rev:
                for row in results:
                    for hit in row["rows"]:
                        if hit["thumb"].startswith("data:"):
                            hit["thumb"] = ""
                try:
                    history("add", results)
                except sqlite3.Error:
                    yield 'data: {"warning":"历史记录未保存"}\n\n'
        finally:
            for t in tasks.values():
                if not t.done():
                    t.cancel()

    return StreamingResponse(events(), media_type="text/event-stream")


@app.post("/api/cancel/{uid}/{key}")
async def cancel(uid: UUID, key: str):
    task = running.get((uid, key))
    if task:
        task.cancel()
    return {"found": bool(task)}


app.mount("/", StaticFiles(directory=ROOT / "dist", html=True))
