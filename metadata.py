"""Reads a video folder: finds the files and parses youtube-metadata.md, then checks everything YouTube would
reject or silently ignore, before anything is uploaded.

The metadata format (see D:\\NAG-CODE\\Videos\\*\\youtube-metadata.md):

    Video file: `name.mp4`            Thumbnail: `name.jpg`            Subtitle file ...: `name.srt`
    ## Title (pick one)               numbered list; "(recommended)" marks the default
    ## Description                    sent as written
    ## Tags                           comma separated
    ## Settings                       "- Category: ...", "- Audience: ...", "- Altered or synthetic content: ...",
                                      "- Language: ...", "- Default comments: ...", optional "- Playlist: ...",
                                      optional "- Visibility: private|unlisted|public", optional
                                      "- Publish at: 2026-12-01 18:00" (local time)
    ## Pinned comment (suggested)     kept for after the video is public
"""

import re
from datetime import datetime
from pathlib import Path

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv", ".flv", ".mpg", ".mpeg"}
IMAGE_EXT = {".jpg", ".jpeg", ".png"}
SUB_EXT = {".srt", ".vtt", ".sbv"}
METADATA_NAMES = ("youtube-metadata.md", "metadata.md", "youtubemetadata.md")

# YouTube's category ids (the assignable ones, region US/IN).
CATEGORIES = {
    "film & animation": "1", "autos & vehicles": "2", "music": "10", "pets & animals": "15", "sports": "17",
    "travel & events": "19", "gaming": "20", "people & blogs": "22", "comedy": "23", "entertainment": "24",
    "news & politics": "25", "howto & style": "26", "how-to & style": "26", "education": "27",
    "science & technology": "28", "science & tech": "28", "nonprofits & activism": "29",
}
LANGS = {"english": "en", "hindi": "hi", "telugu": "te", "tamil": "ta", "kannada": "kn", "malayalam": "ml",
         "marathi": "mr", "bengali": "bn", "spanish": "es", "french": "fr", "german": "de"}


def _sections(text: str) -> dict[str, str]:
    out, name, buf = {}, "_top", []
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            out[name] = "\n".join(buf).strip()
            name, buf = m.group(1).strip().lower(), []
        else:
            buf.append(line)
    out[name] = "\n".join(buf).strip()
    return out


def _section(secs: dict, *starts: str) -> str:
    for key, value in secs.items():
        if any(key.startswith(s) for s in starts):
            return value
    return ""


def _named_file(top: str, label: str) -> str | None:
    m = re.search(rf"{label}[^:\n]*:\s*`([^`]+)`", top, re.I)
    return m.group(1) if m else None


def _settings(block: str) -> dict[str, str]:
    out = {}
    for line in block.splitlines():
        m = re.match(r"^\s*[-*]\s*([^:]+):\s*(.+?)\s*$", line)
        if m:
            out[m.group(1).strip().lower()] = m.group(2).strip()
    return out


def _yes(value: str | None) -> bool | None:
    if not value:
        return None
    v = value.lower()
    if v.startswith(("yes", "true", "on")):
        return True
    if v.startswith(("no", "false", "off", "not")):
        return False
    return None


def parse_chapters(description: str) -> list[tuple[int, str]]:
    chapters = []
    for line in description.splitlines():
        m = re.match(r"^\s*(?:(\d+):)?(\d{1,2}):(\d{2})\s+(.+)$", line)
        if m:
            h, mnt, s = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
            chapters.append((h * 3600 + mnt * 60 + s, m.group(4).strip()))
    return chapters


def read_folder(folder: Path) -> dict:
    """Everything needed to upload one video folder, plus the problems found."""
    files = [p for p in folder.iterdir() if p.is_file()]
    md = next((p for p in files if p.name.lower() in METADATA_NAMES), None) or \
        next((p for p in files if p.suffix.lower() == ".md"), None)
    text = md.read_text(encoding="utf-8") if md else ""
    secs = _sections(text)
    top = secs.get("_top", "")

    def pick(label: str, exts: set[str]) -> Path | None:
        named = _named_file(top, label)
        if named and (folder / named).exists():
            return folder / named
        found = sorted((p for p in files if p.suffix.lower() in exts), key=lambda p: -p.stat().st_size)
        return found[0] if found else None

    video = pick("video file", VIDEO_EXT)
    thumb = pick("thumbnail", IMAGE_EXT)
    subs = pick("subtitle", SUB_EXT)

    titles, recommended = [], 0
    for line in _section(secs, "title").splitlines():
        m = re.match(r"^\s*(?:\d+[.)]|[-*])\s+(.+?)\s*$", line)
        if m:
            t = m.group(1)
            if re.search(r"\(recommended\)\s*$", t, re.I):
                recommended = len(titles)
                t = re.sub(r"\s*\(recommended\)\s*$", "", t, flags=re.I)
            titles.append(t.strip())
    if not titles:
        h1 = re.search(r"^#\s+(?:YouTube Metadata:\s*)?(.+)$", text, re.M)
        if h1:
            titles.append(h1.group(1).strip())

    description = _section(secs, "description")
    tags = [t.strip() for t in re.split(r"[,\n]", _section(secs, "tags")) if t.strip()]
    st = _settings(_section(secs, "settings"))
    cat_name = re.split(r"\s*\(", st.get("category", "Science & Technology"))[0].strip().lower()
    lang_name = re.split(r"\s*[(,]", st.get("language", "English"))[0].strip().lower()
    publish_at = None
    if st.get("publish at"):
        try:
            publish_at = datetime.strptime(st["publish at"], "%Y-%m-%d %H:%M").astimezone().isoformat()
        except ValueError:
            publish_at = "invalid"

    meta = {
        "folder": folder.name,
        "metadata_file": md.name if md else None,
        "video": video.name if video else None,
        "video_bytes": video.stat().st_size if video else 0,
        "thumbnail": thumb.name if thumb else None,
        "subtitles": subs.name if subs else None,
        "titles": titles,
        "recommended": recommended,
        "description": description,
        "tags": tags,
        "category_id": CATEGORIES.get(cat_name, "28"),
        "category": st.get("category", "Science & Technology"),
        "made_for_kids": bool(re.search(r"\bmade for kids\b", st.get("audience", ""), re.I))
                         and not re.search(r"\bnot\b", st.get("audience", ""), re.I),
        "synthetic": bool(_yes(st.get("altered or synthetic content"))),
        "language": LANGS.get(lang_name, "en"),
        "comments": _yes(st.get("default comments")) is not False,
        "playlist": st.get("playlist"),
        "visibility": (st.get("visibility") or "private").lower(),
        "publish_at": publish_at,
        "pinned_comment": _section(secs, "pinned comment"),
    }
    meta["problems"], meta["warnings"] = check(meta, folder)
    return meta


def check(m: dict, folder: Path) -> tuple[list[str], list[str]]:
    problems, warnings = [], []
    if not m["metadata_file"]:
        problems.append("No youtube-metadata.md in this folder.")
    if not m["video"]:
        problems.append("No video file in this folder.")
    if not m["titles"]:
        problems.append("No title found (## Title section).")
    for t in m["titles"]:
        if len(t) > 100:
            problems.append(f"Title is {len(t)} characters; YouTube allows 100: {t[:60]}…")
        if "<" in t or ">" in t:
            problems.append(f"Title can't contain < or >: {t[:60]}")
        elif len(t) > 70:
            warnings.append(f"Title over 70 characters gets cut off in search: {t[:60]}…")
    d = m["description"]
    if not d:
        warnings.append("Description is empty.")
    if len(d.encode("utf-8")) > 5000:
        problems.append(f"Description is {len(d.encode('utf-8'))} bytes; YouTube allows 5000.")
    if "<" in d or ">" in d:
        problems.append("Description can't contain < or > (YouTube rejects them).")
    tag_len = sum(len(t) + (2 if " " in t else 0) for t in m["tags"]) + max(len(m["tags"]) - 1, 0)
    if tag_len > 500:
        warnings.append(f"Tags add up to {tag_len} characters; YouTube allows 500, so the last ones will be left out.")
    chapters = parse_chapters(d)
    if chapters:
        if chapters[0][0] != 0:
            warnings.append("Chapters must start at 0:00, or YouTube ignores them.")
        if len(chapters) < 3:
            warnings.append("YouTube needs at least 3 chapters.")
        for (a, name), (b, _) in zip(chapters, chapters[1:]):
            if b - a < 10:
                warnings.append(f"Chapter '{name}' is under 10 seconds; YouTube ignores all chapters then.")
    if m["thumbnail"]:
        p = folder / m["thumbnail"]
        if p.stat().st_size > 2 * 1024 * 1024:
            problems.append(f"Thumbnail is {p.stat().st_size / 1048576:.1f} MB; YouTube allows 2 MB.")
        try:
            from PIL import Image

            w, h = Image.open(p).size
            if w < 640:
                problems.append(f"Thumbnail is {w}x{h}; YouTube needs at least 640 wide (1280x720 is best).")
            elif abs(w / h - 16 / 9) > 0.02:
                warnings.append(f"Thumbnail is {w}x{h}, not 16:9; YouTube will letterbox it.")
        except Exception as e:
            problems.append(f"Thumbnail can't be read: {e}")
    else:
        warnings.append("No thumbnail; YouTube will pick a frame.")
    if m["visibility"] not in ("private", "unlisted", "public"):
        problems.append(f"Visibility '{m['visibility']}' should be private, unlisted or public.")
    if m["publish_at"] == "invalid":
        problems.append("Publish at must look like 2026-12-01 18:00.")
    return problems, warnings
