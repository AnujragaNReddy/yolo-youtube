"""One-off channel tidy-up for FreaKING_YOLO: description, keywords, country, playlists, home-page shelves,
cleaner titles and a "watch next" line on each explainer. Safe to re-run: it finds what it already made.

    python channel_setup.py           # apply
    python channel_setup.py --dry     # show what would change
"""
import json
import sys
import time

import youtube

DRY = "--dry" in sys.argv

DESCRIPTION = """Big questions, explained in stunning 4K.

What happens if you fall into a black hole? What's at the bottom of the Mariana Trench? Will AI take your job? What will India look like in 2050? Every video takes one big question about science, space, AI or the future, and answers it with real data and cinematic visuals. Sources are always in the description.

New explainers and Shorts every week. Subscribe if you like big questions.

Also on this channel: BGMI gameplay from the Yolo(BNS) team (see the BGMI playlist)."""

KEYWORDS = ('"science explained" "space" "artificial intelligence" "AI" "future" "black hole" "mariana trench" '
            '"explainer" "4K documentary" "India 2050" "technology" "facts" "BGMI"')

PLAYLISTS = {
    "Science Explained in 4K": {
        "description": "Space, the deep ocean and how things work, explained with real data and cinematic 4K visuals.",
        "videos": ["Kq7hzPjYTa4", "KIVaNEfAhxY", "qPiUeH29ZOo", "Tq5mx7OroIQ"],
    },
    "AI & The Future": {
        "description": "Where AI came from, what it's doing to jobs, and what the world (and India) could look like next.",
        "videos": ["Jc1S0Nsr8hg", "AJB2ZqnGcMQ", "KjLsL-wkKuc", "DowBQZC5vJ4"],
    },
    "BGMI Gameplay": {
        "description": "Last-zone fights, gun game and squad moments from the Yolo(BNS) team.",
        "videos": ["uG359VygX-U", "ysm3jnGjz4w", "JZO3y5SJtrc", "PkNzOBro634", "UKISLtohmBk", "9gPwBjDfAXY"],
    },
}

TITLE_FIXES = {
    "KIVaNEfAhxY": "What If the Sun Disappeared? A Minute-by-Minute Journey (4K)",
    "KjLsL-wkKuc": "How Will India Look in 2050? Population, Cities, Economy and Space (4K)",
    "DowBQZC5vJ4": "I Built My Own JARVIS That Controls My Laptop & Phone (Free, Voice-Locked)",
}

WATCH_NEXT = "\n\n▶ Watch next: {title} https://youtu.be/{id}\n▶ Full playlist: https://www.youtube.com/playlist?list={pl}"


def step(msg):
    print(("[dry] " if DRY else "") + msg, flush=True)


def main():
    yt = youtube.client()
    ch = yt.channels().list(part="brandingSettings,snippet", mine=True).execute()["items"][0]
    cid = ch["id"]

    # 1. Description, keywords, country, language (brandingSettings is replaced as a whole: keep the rest).
    bs = ch.get("brandingSettings", {})
    chan = dict(bs.get("channel", {}))
    chan.pop("title", None)
    chan.update(description=DESCRIPTION, keywords=KEYWORDS, country="IN", defaultLanguage="en")
    step("channel description, keywords, country IN, language en")
    if not DRY:
        yt.channels().update(part="brandingSettings", body={"id": cid, "brandingSettings": {**bs, "channel": chan}}).execute()

    # 2. Playlists (reuse ones with the same name), in the order given.
    existing, tok = {}, None
    while True:
        r = yt.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=tok).execute()
        existing.update({p["snippet"]["title"]: p["id"] for p in r["items"]})
        tok = r.get("nextPageToken")
        if not tok:
            break
    ids = {}
    for name, spec in PLAYLISTS.items():
        pid = existing.get(name)
        if not pid:
            step(f"create playlist {name}")
            if not DRY:
                pid = yt.playlists().insert(part="snippet,status", body={
                    "snippet": {"title": name, "description": spec["description"], "defaultLanguage": "en"},
                    "status": {"privacyStatus": "public"}}).execute()["id"]
        ids[name] = pid
        have = set()
        if pid and name in existing:
            try:
                r = yt.playlistItems().list(part="contentDetails", playlistId=pid, maxResults=50).execute()
                have = {i["contentDetails"]["videoId"] for i in r["items"]}
            except Exception:
                have = set()  # a brand-new playlist can take a while to become readable
        for pos, vid in enumerate(spec["videos"]):
            if vid in have:
                continue
            step(f"  add {vid} to {name}")
            if not DRY:
                for attempt in range(8):
                    try:
                        yt.playlistItems().insert(part="snippet", body={"snippet": {
                            "playlistId": pid, "position": pos, "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
                        break
                    except Exception as e:
                        if "playlistNotFound" not in str(e) or attempt == 7:
                            raise
                        time.sleep(5 + attempt * 5)

    # 3. Home-page shelves: one per playlist, science first.
    try:
        secs = yt.channelSections().list(part="contentDetails,snippet", channelId=cid).execute().get("items", [])
        shown = {p for s in secs for p in (s.get("contentDetails", {}).get("playlists") or [])}
        for i, name in enumerate(["Science Explained in 4K", "AI & The Future", "BGMI Gameplay"]):
            if ids.get(name) and ids[name] not in shown:
                step(f"home shelf: {name}")
                if not DRY:
                    yt.channelSections().insert(part="snippet,contentDetails", body={
                        "snippet": {"type": "singlePlaylist", "position": i},
                        "contentDetails": {"playlists": [ids[name]]}}).execute()
    except Exception as e:
        print("  home shelves skipped:", youtube.error_text(e))

    # 4. Titles and a "watch next" line on each explainer.
    order = {}
    for name in ("Science Explained in 4K", "AI & The Future"):
        vids = PLAYLISTS[name]["videos"]
        for i, v in enumerate(vids):
            order[v] = (vids[(i + 1) % len(vids)], ids.get(name) or "")
    vids = list(TITLE_FIXES) + [v for v in order if v not in TITLE_FIXES]
    items = {v["id"]: v for v in yt.videos().list(part="snippet", id=",".join(vids)).execute()["items"]}
    titles = {v["id"]: v["snippet"]["title"] for v in yt.videos().list(part="snippet", id=",".join(order)).execute()["items"]}
    for vid in vids:
        sn = items[vid]["snippet"]
        new = {k: sn[k] for k in ("title", "description", "categoryId") if k in sn}
        for k in ("tags", "defaultLanguage", "defaultAudioLanguage"):
            if k in sn:
                new[k] = sn[k]
        changed = []
        if vid in TITLE_FIXES and sn["title"] != TITLE_FIXES[vid]:
            new["title"] = TITLE_FIXES[vid]
            changed.append("title")
        if vid in order and "▶ Watch next:" not in sn.get("description", ""):
            nxt, pl = order[vid]
            add = WATCH_NEXT.format(title=TITLE_FIXES.get(nxt, titles.get(nxt, "")), id=nxt, pl=pl)
            if len((sn.get("description", "") + add).encode()) <= 5000:
                new["description"] = sn.get("description", "") + add
                changed.append("watch-next")
        if changed:
            step(f"video {vid}: {', '.join(changed)}  ({new['title']})")
            if not DRY:
                yt.videos().update(part="snippet", body={"id": vid, "snippet": new}).execute()
    print(json.dumps(ids, indent=1))


if __name__ == "__main__":
    main()
