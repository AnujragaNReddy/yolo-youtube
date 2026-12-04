"""The yolo-youtube app: watches the Videos folder, shows each video for review, uploads what you approve."""

import json
import os
import queue
import threading
import time
from datetime import datetime
from pathlib import Path

import hmac
import secrets

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

import metadata
import youtube

ROOT = Path(__file__).resolve().parent
VIDEOS = Path(os.getenv("VIDEOS_DIR", r"D:\NAG-CODE\Videos"))
STATUS = "status.json"
SETTLE_SECONDS = 20  # a file changed this recently is probably still being copied in

app = FastAPI(title="yolo-youtube")

# Other devices on the network need the access key (it can upload to the channel); this PC doesn't.
KEY_FILE = ROOT / "data" / "access_key.txt"
if not KEY_FILE.exists():
    KEY_FILE.parent.mkdir(exist_ok=True)
    KEY_FILE.write_text(secrets.token_urlsafe(18))
ACCESS_KEY = KEY_FILE.read_text().strip()
COOKIE = "yy_key"


def _key_ok(value: str | None) -> bool:
    return bool(value) and hmac.compare_digest(value, ACCESS_KEY)


@app.middleware("http")
async def guard(request: Request, call_next):
    client = request.client.host if request.client else ""
    if client in ("127.0.0.1", "::1"):
        return await call_next(request)
    given = request.query_params.get("key")
    if _key_ok(given):
        resp = RedirectResponse(request.url.path, status_code=303)
        resp.set_cookie(COOKIE, given, max_age=60 * 60 * 24 * 365, httponly=True, samesite="strict")
        return resp
    if not _key_ok(request.cookies.get(COOKIE)):
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": "This device needs the access link."}, status_code=401)
        return HTMLResponse("<body style='font:16px system-ui;background:#0f1115;color:#e7e9ee;padding:40px'>"
                            "<h2>yolo-youtube</h2><p>This device needs the access link. On the PC running yolo-youtube, "
                            "look at its window for the 'Other devices' link.</p></body>", status_code=401)
    return await call_next(request)


_jobs: queue.Queue = queue.Queue()
_lock = threading.Lock()
_channel: dict = {}


# ------------------------------------------------------------------ settings (data/settings.json)

SETTINGS_FILE = ROOT / "data" / "settings.json"
DEFAULTS = {"auto_upload": False}


def settings() -> dict:
    try:
        return {**DEFAULTS, **json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def save_settings(values: dict) -> dict:
    s = {**settings(), **{k: v for k, v in values.items() if k in DEFAULTS}}
    SETTINGS_FILE.parent.mkdir(exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(s, indent=2), encoding="utf-8")
    return s


def _folder(name: str) -> Path:
    p = (VIDEOS / name).resolve()
    if p.parent != VIDEOS.resolve() or not p.is_dir():
        raise HTTPException(404, "No such video folder.")
    return p


def _load(folder: Path) -> dict:
    try:
        return json.loads((folder / STATUS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(folder: Path, state: dict) -> None:
    with _lock:
        tmp = folder / (STATUS + ".tmp")
        tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(folder / STATUS)


def _copying(folder: Path) -> bool:
    now = time.time()
    return any(now - p.stat().st_mtime < SETTLE_SECONDS for p in folder.iterdir() if p.is_file() and p.name != STATUS)


def _summary(folder: Path) -> dict:
    state = _load(folder)
    try:
        meta = metadata.read_folder(folder)
    except Exception as e:
        meta = {"folder": folder.name, "titles": [], "problems": [f"Couldn't read this folder: {e}"], "warnings": []}
    phase = state.get("phase") or ("copying" if _copying(folder) else "blocked" if meta["problems"] else "review")
    return {**meta, "state": state, "phase": phase}


# ------------------------------------------------------------------ worker: one upload at a time

def _worker() -> None:
    while True:
        name, title, auto = _jobs.get()
        folder = VIDEOS / name
        state = _load(folder)
        logs = state.setdefault("log", [])

        def log(msg: str) -> None:
            logs.append(f"{datetime.now():%H:%M:%S} {msg}")
            del logs[:-60]
            print(f"[{name}] {msg}", flush=True)
            _save(folder, state)

        try:
            meta = metadata.read_folder(folder)
            if meta["problems"]:
                raise RuntimeError("; ".join(meta["problems"]))
            state.pop("error", None)
            state["title"] = title
            if auto:
                # Auto-uploads are always private and never scheduled: nothing goes public without you.
                meta["visibility"], meta["publish_at"] = "private", None
            youtube.upload(folder, meta, title, state, lambda: _save(folder, state), log)
            log("Done")
        except Exception as e:
            msg = youtube.error_text(e)
            transient = ("quota", "upload limit", "unable to find the server", "timed out", "connection", "temporarily")
            if auto and any(k in msg.lower() for k in transient):
                # Out of YouTube's daily allowance: wait and try again later instead of failing.
                state["phase"] = "waiting"
                # Full videos retry every 10 minutes, Shorts hourly, so a long video gets the first free slot.
                wait = 3600 if name.startswith("Short-") else 600
                state["retry_after"] = time.time() + wait
                state["error"] = msg + f" Retrying automatically every {wait // 60} minutes."
                log(f"Waiting for YouTube's limit to reset; will retry in {wait // 60} minutes")
            else:
                state["phase"] = "failed"
                state["error"] = msg
                log(f"Failed: {state['error']}")
        _save(folder, state)


def _recover() -> None:
    """An upload that was running when the app stopped can't continue by itself: mark it for Retry."""
    if not VIDEOS.exists():
        return
    for folder in VIDEOS.iterdir():
        state = _load(folder) if folder.is_dir() else {}
        if state.get("phase") in ("queued", "uploading", "thumbnail", "captions", "playlist"):
            if state.get("auto"):
                state.update(phase="waiting", retry_after=0, error="The app stopped during the upload; retrying.")
            else:
                state.update(phase="failed", error="The app stopped during the upload. Press Retry to continue.")
            _save(folder, state)


def _queue(folder: Path, state: dict, title: str, auto: bool) -> None:
    state.update(phase="queued", approved=datetime.now().isoformat(timespec="seconds"), title=title, auto=auto)
    _save(folder, state)
    _jobs.put((folder.name, title, auto))


def _auto_watcher() -> None:
    """With auto-upload on, every finished folder that passes the checks is uploaded (private) with its
    recommended title. Folders still being written, with problems, or already handled are left alone."""
    while True:
        time.sleep(10)
        if not settings()["auto_upload"] or not VIDEOS.exists():
            continue
        for folder in sorted((p for p in VIDEOS.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))),
                             key=lambda p: p.stat().st_mtime):
            try:
                info = _summary(folder)
                st = info["state"]
                if info["phase"] == "waiting" and time.time() >= st.get("retry_after", 0):
                    print(f"[auto] retrying {folder.name}", flush=True)
                    _queue(folder, st, st.get("title") or info["titles"][info.get("recommended") or 0], auto=True)
                    continue
                if info["phase"] == "review" and info["titles"]:
                    title = info["titles"][info.get("recommended") or 0]
                    print(f"[auto] uploading {folder.name} as private: {title}", flush=True)
                    _queue(folder, info["state"], title, auto=True)
            except Exception as e:
                print(f"[auto] {folder.name}: {e}", flush=True)


_recover()
threading.Thread(target=_worker, daemon=True, name="uploader").start()
threading.Thread(target=_auto_watcher, daemon=True, name="auto-upload").start()


# ------------------------------------------------------------------ API

class Approve(BaseModel):
    title: str


class Settings(BaseModel):
    auto_upload: bool


@app.get("/api/settings")
def get_settings():
    return settings()


@app.post("/api/settings")
def set_settings(body: Settings):
    return save_settings(body.model_dump())


@app.get("/api/videos")
def videos():
    if not VIDEOS.exists():
        return {"folder": str(VIDEOS), "videos": [], "error": f"{VIDEOS} doesn't exist."}
    folders = sorted((p for p in VIDEOS.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))),
                     key=lambda p: p.stat().st_mtime, reverse=True)
    return {"folder": str(VIDEOS), "videos": [_summary(f) for f in folders]}


@app.get("/api/channel")
def channel():
    global _channel
    if not _channel:
        try:
            _channel = youtube.channel()
        except youtube.NotConnected as e:
            return {"error": str(e)}
        except Exception as e:
            return {"error": youtube.error_text(e)}
    return _channel


@app.post("/api/videos/{name}/approve")
def approve(name: str, body: Approve):
    folder = _folder(name)
    info = _summary(folder)
    title = body.title.strip()
    if info["phase"] not in ("review", "failed", "waiting"):
        raise HTTPException(409, f"This video is {info['phase']}.")
    if info["problems"]:
        raise HTTPException(400, "Fix the problems first: " + "; ".join(info["problems"]))
    if not title or len(title) > 100 or "<" in title or ">" in title:
        raise HTTPException(400, "The title must be 1-100 characters, without < or >.")
    _queue(folder, info["state"], title, auto=bool(info["state"].get("auto")) and info["phase"] == "failed")
    return {"ok": True}


@app.post("/api/videos/{name}/reset")
def reset(name: str):
    """Forget a failed attempt that never uploaded the video, so it goes back to review."""
    folder = _folder(name)
    state = _load(folder)
    if state.get("steps", {}).get("video"):
        raise HTTPException(409, "The video is already on YouTube; use Retry to finish the remaining steps.")
    (folder / STATUS).unlink(missing_ok=True)
    return {"ok": True}


@app.get("/api/videos/{name}/thumbnail")
def thumbnail(name: str):
    folder = _folder(name)
    meta = metadata.read_folder(folder)
    if not meta["thumbnail"]:
        raise HTTPException(404)
    return FileResponse(folder / meta["thumbnail"])


@app.get("/")
def index():
    return HTMLResponse((ROOT / "index.html").read_text(encoding="utf-8"))
