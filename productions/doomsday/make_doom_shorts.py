"""Cut 5 Shorts from the finished Doomsday video (in its staging folder) and hand them to auto-upload.
Each Short links to the full video once it has a YouTube ID (pass it with --full <id>), otherwise to the channel."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
VIDEOS = Path(r"D:\NAG-CODE\Videos")
SRC = HERE / "stage" / "Avengers-Doomsday-Story-Predictions"
if not SRC.exists():  # already moved into Videos for upload
    SRC = VIDEOS / "Avengers-Doomsday-Story-Predictions"
TL = json.load(open(HERE / "web" / "timeline.json", encoding="utf-8"))
S = {s["id"]: s for s in TL["sections"]}

JOBS = [  # id, section, headline, sub, title, hook, pinned
    ("DD1", "doom", "WHO IS|DOCTOR DOOM?", "Avengers: Doomsday's villain", "Who Is Doctor Doom? Avengers: Doomsday's Villain Explained #Shorts",
     "Not an evil Tony Stark. Reed Richards' old friend, a scientist and a sorcerer.", "Did you know Doom and Reed were friends? 👇"),
    ("DD2", "multiverse", "WHAT IS AN|INCURSION?", "when two universes touch", "What Is an Incursion? The Threat Behind Avengers: Doomsday #Shorts",
     "Two universes touch, and both are destroyed.", "Which universe would you save? 👇"),
    ("DD3", "comics", "THE COMIC THAT|PREDICTS DOOMSDAY", "Secret Wars (2015)", "The 2015 Comic That Predicts Avengers: Doomsday #Shorts",
     "Time Runs Out, Battleworld and God Emperor Doom.", "Have you read Secret Wars? 👇"),
    ("DD4", "p3", "STEVE ROGERS|RETURNS AS NOMAD?", "prediction 3 of 8", "Is Steve Rogers Coming Back as Nomad in Avengers: Doomsday? #Shorts",
     "Why Doomsday needs Steve now, and where Peggy fits in.", "Do you want Steve back? 👇"),
    ("DD5", "science", "COULD UNIVERSES|REALLY COLLIDE?", "physicists actually checked", "Could Two Universes Really Collide? Physicists Checked #Shorts",
     "Eternal inflation, bubble universes and a search of NASA's WMAP data.", "Multiverse: science or fiction? 👇"),
]


def main():
    full = sys.argv[sys.argv.index("--full") + 1] if "--full" in sys.argv else None
    link = f"https://youtu.be/{full}" if full else "https://www.youtube.com/@yoloaio"
    # make_short reads words.json from the source folder: write one from the timeline (absolute times).
    words = [{"w": w["w"], "a": w["a"], "b": w["b"]} for s in TL["sections"] for w in s["words"]]
    (SRC / "words.json").write_text(json.dumps(words), encoding="utf-8")
    py = str(ROOT / ".venv" / "Scripts" / "python.exe")
    try:
        for jid, sid, headline, sub, title, hook, pinned in JOBS:
            name = f"Short-{jid}-" + "".join(c if c.isalnum() else "-" for c in title.replace("#Shorts", ""))[:50].strip("-")
            if (VIDEOS / name).exists():
                print(jid, "already in Videos"); continue
            s = S[sid]
            start, end = (s.get("sting") or s["start"]) - 0.3, s["end"] + 0.6
            out = HERE / "stage" / name
            subprocess.run([py, str(ROOT / "make_short.py"), str(SRC), "--start", f"{start:.2f}", "--end", f"{end:.2f}",
                            "--headline", headline, "--sub", sub, "--title", title, "--out", str(out), "--no-srt-file",
                            "--keep-top", "0.88"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            (out / "youtube-metadata.md").write_text(f"""# YouTube Metadata: {title}

Video file: `short.mp4` (1080x1920 vertical, {end - start:.0f} s, captions burned in)

## Title (pick one)
1. {title}  (recommended)

## Description
{hook}

Full video, all 8 predictions: {link}

Fan predictions made before release, based on confirmed details and the comics. Not affiliated with Marvel or Disney. Cast photos: Wikimedia Commons (CC BY / CC BY-SA, credited in the full video's description).

#Shorts #AvengersDoomsday #DoctorDoom

## Tags
avengers doomsday, doctor doom, marvel theories, secret wars, mcu multiverse, avengers doomsday predictions, shorts

## Settings
- Category: Entertainment
- Audience: Not made for kids
- Altered or synthetic content: Yes (AI-generated voice)
- Language: English
- Default comments: On

## Pinned comment (suggested)
{pinned} Full video: {link}
""", encoding="utf-8")
            shutil.move(str(out), str(VIDEOS / name))
            print(jid, f"{end - start:.0f}s ->", name, flush=True)
    finally:
        (SRC / "words.json").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
