from __future__ import annotations

import asyncio
import re
import sqlite3
import shutil
import threading
import webbrowser
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config
from .auth import SessionManager
from .crawler import CrawlOptions, Crawler
from .db import UNKNOWN_DEPTH, GraphDB
from .ig_client import DEFAULT_UA, AuthError, IGError, NotAllowed
from .linkedin import router as linkedin_router

STATIC = Path(__file__).parent / "static"

db = GraphDB(config.DB_PATH)
sessions = SessionManager()
crawler = Crawler(db, sessions)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    from .linkedin import sessions as linkedin_sessions, crawler as linkedin_crawler
    initializers = [asyncio.create_task(s.init()) for s in (sessions, linkedin_sessions)]
    yield
    await crawler.stop()
    for task in initializers:
        task.cancel()
    await asyncio.gather(*initializers, return_exceptions=True)
    await linkedin_crawler.stop()
    await linkedin_sessions.close()
    await sessions.close()


app = FastAPI(title="Instagraph", lifespan=lifespan)
app.include_router(linkedin_router)

app.mount("/static", StaticFiles(directory=STATIC), name="static")

_USERNAME = re.compile(r"^[A-Za-z0-9._]{1,30}$")
_RESERVED = {"accounts", "p", "reel", "reels", "explore", "stories", "direct", "tv"}


def parse_username(text: str) -> str:
    text = text.strip()
    m = re.search(r"instagram\.com/([^/?#\s]+)", text)
    name = m.group(1) if m else text.lstrip("@").strip("/")
    if name.lower() in _RESERVED or not _USERNAME.match(name):
        raise HTTPException(400, "Paste a profile link like https://www.instagram.com/yourname/ or a @username")
    return name.lower()


class StartRequest(BaseModel):
    url: str
    depth: int = Field(1, ge=1, le=5)
    max_accounts: int = Field(200, ge=1, le=50000)
    max_per_list: int = Field(1000, ge=12, le=200000)
    concurrency: int = Field(4, ge=1, le=32)
    delay_ms: int = Field(300, ge=0, le=60000)
    include_followers: bool = True
    include_following: bool = True
    skip_verified: bool = True
    retry_errors: bool = True


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/status")
async def status():
    return {"session": sessions.info(), "crawl": await asyncio.to_thread(crawler.status)}


@app.post("/api/login")
async def login():
    sessions.start_login()
    return {"ok": True}


@app.post("/api/logout")
async def logout():
    if crawler.running:
        raise HTTPException(409, "Stop the crawl first")
    await sessions.logout()
    return {"ok": True}


@app.post("/api/crawl/start")
async def start(req: StartRequest):
    if crawler.running:
        raise HTTPException(409, "A crawl is already running")
    if not (req.include_followers or req.include_following):
        raise HTTPException(400, "Select followers and/or following")
    seed = parse_username(req.url)
    if req.retry_errors:
        db.retry_errors()
    opts = CrawlOptions(**req.model_dump(exclude={"url", "retry_errors"}))
    await crawler.start(seed, opts)
    return {"ok": True, "seed": seed}


@app.post("/api/crawl/stop")
async def stop():
    await crawler.stop()
    return {"ok": True}


@app.post("/api/reset")
async def reset():
    if crawler.running:
        raise HTTPException(409, "Stop the crawl first")
    await asyncio.to_thread(db.clear)
    shutil.rmtree(config.AVATAR_DIR, ignore_errors=True)
    config.AVATAR_DIR.mkdir(exist_ok=True)
    crawler.seed = None
    crawler.log.clear()
    return {"ok": True}


@app.get("/api/graph")
async def graph(root: str = "", min_degree: int = 3, max_nodes: int = 2000, focus: str = "", extra: str = ""):
    min_degree = max(0, min_degree)
    max_nodes = max(10, min(max_nodes, 50000))
    root_pk = root if root.isdigit() else db.get_meta("seed")
    focus_pk = focus if focus.isdigit() else None
    extra_pks = [x for x in extra.split(",") if x.isdigit()][:200]
    return await asyncio.to_thread(db.graph, root_pk, min_degree, max_nodes, focus_pk, extra_pks)


def _user_json(row) -> dict:
    return {
        "pk": row["pk"], "username": row["username"], "full_name": row["full_name"],
        "private": row["is_private"], "verified": row["is_verified"], "status": row["status"],
        "crawled": 1 if row["status"] in ("done", "partial") else 0, "deg": row["deg"],
    }


async def resolve_user(username: str) -> "sqlite3.Row":
    """Find a user by username, looking them up on Instagram if we haven't seen them yet."""
    name = parse_username(username)
    row = db.find_username(name)
    if row:
        return row
    try:
        client = await crawler.client()
        prof = await client.profile(name)
    except NotAllowed:
        raise HTTPException(404, f"Couldn't find @{name} on Instagram")
    except AuthError as e:
        raise HTTPException(401, str(e))
    except IGError as e:
        raise HTTPException(502, f"Instagram error: {e}")
    db.upsert_users([prof], UNKNOWN_DEPTH)
    return db.get_user(prof["pk"])


@app.get("/api/me")
async def me():
    """Who the 'From' field should default to."""
    name = sessions.username or db.get_meta("seed_username")
    if sessions.user_pk:
        row = db.get_user(sessions.user_pk)
        if row and row["username"]:
            name = row["username"]
    if name and sessions.client and not sessions.username:
        sessions.username = name
    return {"username": name, "pk": sessions.user_pk}


class ExploreRequest(BaseModel):
    username: str


@app.post("/api/explore")
async def explore(req: ExploreRequest):
    """Center the map on someone: resolve them and, if needed, fetch their followers/following."""
    row = await resolve_user(req.username)
    if row["pk"] == sessions.user_pk and not sessions.username:
        sessions.username = row["username"]
    if row["pk"] == sessions.user_pk or not db.get_meta("seed"):
        db.set_meta("seed", row["pk"])
        db.set_meta("seed_username", row["username"])
        db.set_depth_min(row["pk"], 0)
    queued = False
    if row["status"] not in ("done", "partial", "crawling"):
        try:
            queued = await crawler.expand(row["pk"])
        except RuntimeError as e:
            raise HTTPException(409, str(e))
    return {"user": _user_json(db.get_user(row["pk"])), "queued": queued}


@app.get("/api/user/{pk}")
async def user(pk: str):
    row = db.get_user(pk) if pk.isdigit() else None
    if not row:
        raise HTTPException(404, "Unknown user")
    return _user_json(row)


@app.get("/api/connections/{pk}")
async def connections(pk: str):
    if not pk.isdigit():
        raise HTTPException(400)
    return {"connections": await asyncio.to_thread(db.connections, pk)}


class SettingsRequest(BaseModel):
    model_config = {"extra": "ignore"}
    max_per_list: int = Field(1000, ge=12, le=200000)
    concurrency: int = Field(4, ge=1, le=32)
    delay_ms: int = Field(300, ge=0, le=60000)
    include_followers: bool = True
    include_following: bool = True
    skip_verified: bool = True


@app.post("/api/settings")
async def settings(req: SettingsRequest):
    """Fetch settings used by click-to-expand and route searches."""
    if not (req.include_followers or req.include_following):
        raise HTTPException(400, "Select followers and/or following")
    crawler.opts = replace(crawler.opts, **req.model_dump())
    if crawler._client and not crawler.running and not crawler.inflight:
        crawler._client.configure(req.concurrency, req.delay_ms)
    return {"ok": True}


class ExpandRequest(BaseModel):
    pk: str


@app.post("/api/expand")
async def expand(req: ExpandRequest):
    if not req.pk.isdigit() or not db.get_user(req.pk):
        raise HTTPException(404, "Unknown user")
    try:
        queued = await crawler.expand(req.pk)
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    return {"ok": True, "queued": queued}


class RouteRequest(BaseModel):
    origin: str
    destination: str
    mutual_only: bool = False
    deepen: bool = False


@app.post("/api/route")
async def route(req: RouteRequest):
    src = await resolve_user(req.origin)
    dst = await resolve_user(req.destination)
    if src["pk"] == dst["pk"]:
        raise HTTPException(400, "From and To are the same person")

    async def search():
        return await asyncio.to_thread(db.routes, src["pk"], dst["pk"], req.mutual_only, 3)

    fetched: list[str] = []
    try:
        routes = await search()
        if not routes:
            # make sure both ends have their own lists loaded, then look again
            ends = [r["pk"] for r in (src, dst) if db.get_user(r["pk"])["status"] not in ("done", "partial")]
            if ends:
                await crawler.crawl_many(ends, "route search")
                fetched += ends
                routes = await search()
        if not routes and req.deepen:
            cands = await asyncio.to_thread(db.frontier, [src["pk"], dst["pk"]], 4)
            await crawler.crawl_many(cands, "searching deeper")
            fetched += cands
            routes = await search()
    except AuthError as e:
        raise HTTPException(401, str(e))
    except IGError as e:
        raise HTTPException(502, f"Instagram error: {e}")

    base = {"origin": _user_json(db.get_user(src["pk"])), "destination": _user_json(db.get_user(dst["pk"])),
            "fetched": len(fetched)}
    if not routes:
        dst_row = db.get_user(dst["pk"])
        hint = ""
        if dst_row["status"] == "skipped":
            hint = f" @{dst_row['username']} is private, so their lists can't be read — a route has to reach them through someone else's list."
        more = await asyncio.to_thread(db.frontier, [src["pk"], dst["pk"]], 1)
        return {**base, "found": False, "can_deepen": bool(more),
                "message": f"No route yet between @{src['username']} and @{dst['username']} "
                           f"among the {db.counts()['users']:,} people found so far.{hint}"}
    return {**base, "found": True, "routes": routes}


@app.get("/api/export")
async def export():
    data = await asyncio.to_thread(db.export)
    return JSONResponse(data, headers={"Content-Disposition": 'attachment; filename="instagraph.json"'})


_avatar_http: httpx.AsyncClient | None = None


@app.get("/api/avatar/{pk}")
async def avatar(pk: str):
    global _avatar_http
    if not pk.isdigit():
        raise HTTPException(400)
    path = config.AVATAR_DIR / f"{pk}.jpg"
    if path.exists():
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})
    row = db.get_user(pk)
    if not row or not row["pic"]:
        raise HTTPException(404)
    if _avatar_http is None:
        _avatar_http = httpx.AsyncClient(timeout=15, follow_redirects=True, headers={"User-Agent": DEFAULT_UA})
    try:
        r = await _avatar_http.get(row["pic"])
        r.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(404)
    path.write_bytes(r.content)
    return Response(r.content, media_type=r.headers.get("content-type", "image/jpeg"))


def main() -> None:
    import uvicorn

    url = f"http://{config.HOST}:{config.PORT}"
    print(f"\n  Instagraph running at {url}\n")
    if config.OPEN_BROWSER:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="warning")


if __name__ == "__main__":
    main()
