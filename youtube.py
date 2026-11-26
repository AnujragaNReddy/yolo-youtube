"""YouTube API: sign-in, and the upload of one prepared video folder.

An upload is four steps, each saved to the folder's status.json as it finishes, so a retry after a failure
picks up where it stopped instead of uploading a 2 GB video twice:
video -> thumbnail -> captions -> playlist.
"""

import json
import random
import time
from datetime import datetime
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).resolve().parent
TOKEN = ROOT / "data" / "token.json"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
CHUNK = 32 * 1024 * 1024
RETRY_STATUS = {500, 502, 503, 504}


class NotConnected(Exception):
    pass


def client():
    if not TOKEN.exists():
        raise NotConnected("Not connected to YouTube. Run: python connect.py")
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN.write_text(creds.to_json())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def channel() -> dict:
    ch = client().channels().list(part="snippet,statistics", mine=True).execute()["items"][0]
    return {"id": ch["id"], "title": ch["snippet"]["title"], "handle": ch["snippet"].get("customUrl", ""),
            "thumbnail": ch["snippet"]["thumbnails"]["default"]["url"],
            "subscribers": ch["statistics"].get("subscriberCount"), "videos": ch["statistics"].get("videoCount")}


def fit_tags(tags: list[str]) -> list[str]:
    """YouTube counts tags as written in its box: quotes around ones with spaces, plus a comma between."""
    out, total = [], 0
    for t in tags:
        cost = len(t) + (2 if " " in t else 0) + (1 if out else 0)
        if total + cost > 500:
            break
        out.append(t)
        total += cost
    return out


def _retry(fn, what: str, log):
    for attempt in range(6):
        try:
            return fn()
        except HttpError as e:
            if e.resp.status not in RETRY_STATUS or attempt == 5:
                raise
            err = f"HTTP {e.resp.status}"
        except (ConnectionError, TimeoutError, OSError) as e:
            if attempt == 5:
                raise
            err = str(e)
        wait = min(2 ** attempt + random.random(), 60)
        log(f"{what}: {err}; retrying in {wait:.0f}s")
        time.sleep(wait)


def _error_text(e: Exception) -> str:
    if isinstance(e, HttpError):
        try:
            err = json.loads(e.content)["error"]
            reason = (err.get("errors") or [{}])[0].get("reason", "")
            if reason == "quotaExceeded":
                return "YouTube's daily API quota is used up. It resets at midnight Pacific time (1:30 pm IST)."
            if reason == "uploadLimitExceeded":
                return "This channel has hit YouTube's daily upload limit. Try again tomorrow."
            return f"{err.get('message', '')} ({reason or e.resp.status})"
        except Exception:
            return str(e)
    return str(e)


def upload(folder: Path, meta: dict, title: str, state: dict, save, log) -> None:
    """Runs the remaining steps for one folder. `state` is its status.json; `save()` writes it."""
    yt = client()
    steps = state.setdefault("steps", {})

    if not steps.get("video"):
        state["phase"] = "uploading"
        body = {
            "snippet": {"title": title, "description": meta["description"], "tags": fit_tags(meta["tags"]),
                        "categoryId": meta["category_id"], "defaultLanguage": meta["language"],
                        "defaultAudioLanguage": meta["language"]},
            "status": {"privacyStatus": "private" if meta["publish_at"] else meta["visibility"],
                       "selfDeclaredMadeForKids": meta["made_for_kids"],
                       "containsSyntheticMedia": meta["synthetic"], "embeddable": True,
                       "publicStatsViewable": True},
        }
        if meta["publish_at"]:
            body["status"]["publishAt"] = meta["publish_at"]
        media = MediaFileUpload(str(folder / meta["video"]), chunksize=CHUNK, resumable=True,
                                mimetype="video/*")
        request = yt.videos().insert(part="snippet,status", body=body, media_body=media,
                                     notifySubscribers=meta["visibility"] == "public")
        started, response = time.time(), None
        log(f"Uploading {meta['video']} ({meta['video_bytes'] / 1e9:.2f} GB)")
        while response is None:
            status, response = _retry(request.next_chunk, "Upload", log)
            if status:
                done = status.resumable_progress
                rate = done / max(time.time() - started, 1)
                state["progress"] = {"done": done, "total": meta["video_bytes"], "rate": rate,
                                     "eta": (meta["video_bytes"] - done) / rate if rate else None}
                save()
        vid = response["id"]
        steps["video"] = {"id": vid, "url": f"https://youtu.be/{vid}", "studio": f"https://studio.youtube.com/video/{vid}/edit",
                          "privacy": response["status"]["privacyStatus"], "at": datetime.now().isoformat(timespec="seconds")}
        state["progress"] = {"done": meta["video_bytes"], "total": meta["video_bytes"]}
        if response["status"]["privacyStatus"] != body["status"]["privacyStatus"]:
            state["note"] = (f"YouTube set it to {response['status']['privacyStatus']}: uploads from an API project "
                             "Google hasn't audited stay private. Make it public in YouTube Studio.")
        log(f"Video uploaded: {steps['video']['url']}")
        save()
    vid = steps["video"]["id"]

    if meta["thumbnail"] and not steps.get("thumbnail"):
        state["phase"] = "thumbnail"
        save()
        path = folder / meta["thumbnail"]
        mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
        _retry(lambda: yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(path), mimetype=mime)).execute(),
               "Thumbnail", log)
        steps["thumbnail"] = True
        log("Thumbnail set")
        save()

    if meta["subtitles"] and not steps.get("captions"):
        state["phase"] = "captions"
        save()
        path = folder / meta["subtitles"]
        _retry(lambda: yt.captions().insert(
            part="snippet", body={"snippet": {"videoId": vid, "language": meta["language"], "name": "",
                                              "isDraft": False}},
            media_body=MediaFileUpload(str(path), mimetype="application/octet-stream")).execute(), "Captions", log)
        steps["captions"] = True
        log("Captions added")
        save()

    if meta["playlist"] and not steps.get("playlist"):
        state["phase"] = "playlist"
        save()
        pid = _playlist_id(yt, meta["playlist"], log)
        _retry(lambda: yt.playlistItems().insert(part="snippet", body={"snippet": {
            "playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute(), "Playlist", log)
        steps["playlist"] = pid
        log(f"Added to playlist {meta['playlist']}")
        save()

    state["phase"] = "done"
    state["finished"] = datetime.now().isoformat(timespec="seconds")
    save()


def _playlist_id(yt, name: str, log) -> str:
    token = None
    while True:
        res = yt.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=token).execute()
        for p in res.get("items", []):
            if p["snippet"]["title"].strip().lower() == name.strip().lower():
                return p["id"]
        token = res.get("nextPageToken")
        if not token:
            break
    log(f"Creating playlist {name}")
    return yt.playlists().insert(part="snippet,status", body={
        "snippet": {"title": name}, "status": {"privacyStatus": "public"}}).execute()["id"]


error_text = _error_text
