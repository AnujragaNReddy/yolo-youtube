"""Lay the narration sections on one timeline: web/timeline.json (section start/end, absolute word times).
A short "PREDICTION n" sting sits before each prediction; a breath between other sections."""
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
A = HERE / "audio"


def dur(p: Path) -> float:
    ff = next(Path.home().glob("AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg-*/bin/ffprobe.exe"))
    return float(subprocess.run([str(ff), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout)


def main():
    lines = json.load(open(A / "words.json", encoding="utf-8"))
    t, secs = 1.6, []
    for l in lines:
        sting = 2.2 if l["id"].startswith("p") else 0.0
        t += sting
        d = dur(A / f"{l['id']}.mp3")
        secs.append({"id": l["id"], "sting": t - sting if sting else None, "start": round(t, 3), "end": round(t + d, 3),
                     "words": [{"w": w["w"], "a": round(t + w["t"], 3), "b": round(t + w["t"] + w["d"], 3)} for w in l["words"]]})
        t += d + (0.9 if l["id"] not in ("outro",) else 0)
    total = round(t + 4.0, 2)
    json.dump({"total": total, "sections": secs}, open(HERE / "web" / "timeline.json", "w", encoding="utf-8"), indent=1)
    print("total", total, "s;", ", ".join(f"{s['id']}@{s['start']:.0f}" for s in secs))


if __name__ == "__main__":
    main()
