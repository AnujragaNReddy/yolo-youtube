"""Cut a vertical YouTube Short out of a long video folder.

    python make_short.py "D:\\NAG-CODE\\Videos\\Can-AI-Replace-Your-Job" --start 4:13 --end 4:59 \
        --headline "IS AI COMING FOR|YOUR JOB?" --sub "Take the 4-question test" --title "..."

Layout (1080x1920): a blurred, darkened copy of the video fills the screen; the whole 16:9 frame sits in the
middle (so wide layouts aren't cropped), with the source's burned-in subtitle strip trimmed off; a headline
above; big captions from the folder's .srt below. Writes a new folder next to the source,
"<name>-Short", with short.mp4 and a youtube-metadata.md, so the app shows it for review like any video.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

import metadata

FONT_BOLD = "C\\:/Windows/Fonts/segoeuib.ttf"
FONT = "C\\:/Windows/Fonts/segoeui.ttf"


def ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for p in Path.home().glob("AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe"):
        return str(p)
    sys.exit("FFmpeg not found. Install it: winget install Gyan.FFmpeg")


def secs(t: str) -> float:
    parts = [float(x) for x in t.split(":")]
    return sum(v * 60 ** i for i, v in enumerate(reversed(parts)))


def stamp(s: float) -> str:
    s = max(s, 0)
    return f"{int(s // 3600):02}:{int(s % 3600 // 60):02}:{int(s % 60):02},{int(round(s % 1 * 1000)):03}"


def cut_srt(srt: Path, start: float, end: float, out: Path) -> None:
    blocks = re.split(r"\n\s*\n", srt.read_text(encoding="utf-8-sig").strip())
    rows = []
    for b in blocks:
        m = re.search(r"(\d+:\d+:\d+[,.]\d+)\s*-->\s*(\d+:\d+:\d+[,.]\d+)\s*\n(.+)", b, re.S)
        if not m:
            continue
        a, z = secs(m.group(1).replace(",", ".")), secs(m.group(2).replace(",", "."))
        if z <= start or a >= end:
            continue
        rows.append((max(a, start) - start, min(z, end) - start, " ".join(m.group(3).split())))
    # Source cues overlap by ~0.2 s; end each one where the next begins so two never show at once.
    for i in range(len(rows) - 1):
        if rows[i][1] > rows[i + 1][0]:
            rows[i] = (rows[i][0], rows[i + 1][0], rows[i][2])
    out.write_text("\n\n".join(f"{i}\n{stamp(a)} --> {stamp(z)}\n{t}" for i, (a, z, t) in enumerate(rows, 1)) + "\n",
                   encoding="utf-8")


def words_srt(words_json: Path, start: float, end: float, out: Path) -> None:
    """Short, punchy captions (up to 4 words) from Whisper word timings."""
    import json

    ws = [w for w in json.loads(words_json.read_text(encoding="utf-8")) if w["b"] > start and w["a"] < end]
    chunks, cur = [], []
    for w in ws:
        cur.append(w)
        if len(cur) >= 4 or w["w"].endswith((".", ",", "?", "!", ":")):
            chunks.append(cur); cur = []
    if cur:
        chunks.append(cur)
    rows = []
    for i, c in enumerate(chunks):
        a = max(c[0]["a"], start) - start
        z = min((chunks[i + 1][0]["a"] if i + 1 < len(chunks) else c[-1]["b"] + 0.4), end) - start
        rows.append((a, z, "".join((w["w"] if w["w"][:1] in "-'" else " " + w["w"]) for w in c).strip()))
    nl = chr(10)
    out.write_text((nl * 2).join(f"{i}{nl}{stamp(a)} --> {stamp(z)}{nl}{t}" for i, (a, z, t) in enumerate(rows, 1)) + nl,
                   encoding="utf-8")


def esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\u2019")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--headline", required=True, help="use | for a line break")
    ap.add_argument("--sub", default="")
    ap.add_argument("--title", required=True)
    ap.add_argument("--keep-top", type=float, default=0.86, help="share of the frame height kept (drops burned subs)")
    ap.add_argument("--out", help="output folder (default: <folder>-Short next to the source)")
    ap.add_argument("--no-srt-file", action="store_true", help="don't copy the captions file (saves upload quota)")
    args = ap.parse_args()

    src = Path(args.folder)
    meta = metadata.read_folder(src)
    start, end = secs(args.start), secs(args.end)
    out_dir = Path(args.out) if args.out else src.parent / f"{src.name}-Short"
    work = Path(__file__).resolve().parent / ".dev" / "short"
    work.mkdir(parents=True, exist_ok=True)
    srt = work / "captions.srt"
    if (src / "words.json").exists():
        words_srt(src / "words.json", start, end, srt)
        meta["subtitles"] = "words.json"
    elif meta["subtitles"]:
        cut_srt(src / meta["subtitles"], start, end, srt)

    lines = args.headline.split("|")
    draw = []
    y0 = 300 if len(lines) > 1 else 380
    for i, line in enumerate(lines):
        color = "0x5fd4ff" if i == len(lines) - 1 else "white"
        draw.append(f"drawtext=expansion=none:fontfile='{FONT_BOLD}':text='{esc(line)}':fontsize=104:fontcolor={color}:"
                    f"x=(w-text_w)/2:y={y0 + i * 124}:shadowcolor=black@0.7:shadowx=4:shadowy=4")
    if args.sub:
        draw.append(f"drawtext=expansion=none:fontfile='{FONT}':text='{esc(args.sub)}':fontsize=54:fontcolor=white@0.9:"
                    f"x=(w-text_w)/2:y={y0 + len(lines) * 124 + 24}:shadowcolor=black@0.7:shadowx=3:shadowy=3")
    draw.append(f"drawtext=expansion=none:fontfile='{FONT}':text='Full video on the channel':fontsize=40:fontcolor=white@0.75:"
                f"x=(w-text_w)/2:y=h-260")

    keep = args.keep_top
    graph = (
        f"[0:v]split=2[a][b];"
        f"[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:3,"
        f"eq=brightness=-0.18:saturation=0.8[bg];"
        f"[b]crop=iw:ih*{keep}:0:0,scale=1080:-2[fg];"
        f"[bg][fg]overlay=0:(H-h)/2[base];"
        f"[base]{','.join(draw)}"
    )
    if meta["subtitles"]:
        style = ("FontName=Segoe UI Semibold,Fontsize=13,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
                 "BackColour=&H80000000,BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=62,MarginL=20,MarginR=20")
        srt_arg = str(srt).replace("\\", "/").replace(":", "\\:")
        graph += f",subtitles='{srt_arg}':force_style='{style}'"
    graph += "[v]"

    tmp = work / f"short_{src.name}_{int(start)}.mp4"
    cmd = [ffmpeg(), "-y", "-v", "error", "-stats", "-ss", str(start), "-to", str(end), "-i", str(src / meta["video"]),
           "-filter_complex", graph, "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
           "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "192k", "-af", f"afade=t=out:st={end - start - 0.6}:d=0.6",
           "-movflags", "+faststart", str(tmp)]
    print("Rendering", f"{end - start:.1f}s", flush=True)
    subprocess.run(cmd, check=True)

    out_dir.mkdir(exist_ok=True)
    shutil.copy2(tmp, out_dir / "short.mp4")
    if meta["subtitles"] and not args.no_srt_file:
        shutil.copy2(srt, out_dir / "short.srt")
    print(f"Wrote {out_dir / 'short.mp4'}")


if __name__ == "__main__":
    main()
