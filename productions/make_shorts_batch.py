"""Cut a batch of Shorts from the channel's own videos and hand them to auto-upload.

For each job: find the clip by its spoken words (Whisper word timings), fix misheard words, render a vertical
Short with make_short.py into a staging folder, write youtube-metadata.md, then move the folder into
D:\\NAG-CODE\\Videos (auto-upload picks it up and uploads it as private).

    python make_shorts_batch.py            # all jobs not done yet
    python make_shorts_batch.py --only SU1 # one job
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = HERE / "sources"
STAGE = HERE / "shorts"
VIDEOS = Path(r"D:\NAG-CODE\Videos")

FULL = {
    "KIVaNEfAhxY": "What If the Sun Disappeared? A Minute-by-Minute Journey (4K)",
    "KjLsL-wkKuc": "How Will India Look in 2050? Population, Cities, Economy and Space (4K)",
    "Jc1S0Nsr8hg": "The Story of AI: From 1950 to 2026 and What Comes Next",
    "DowBQZC5vJ4": "I Built My Own JARVIS That Controls My Laptop & Phone (Free, Voice-Locked)",
    "Kq7hzPjYTa4": "What Happens If You Fall Into a Black Hole? A 4K Journey Past the Event Horizon",
    "Tq5mx7OroIQ": "BHP vs Torque Explained: Which One Actually Makes Your Bike or Car Fast?",
    "qPiUeH29ZOo": "The Deepest Place on Earth: A Journey Into the Mariana Trench",
}
# Whisper mishearings, fixed before they're burned into captions.
FIXES = {
    "KjLsL-wkKuc": {"1.4-6": "1.46", "Gagarnian": "Gaganyaan", "Anterik": "Antariksh", "AUN": "a UN"},
    "Jc1S0Nsr8hg": {"Buy": "by", "ELISA": "ELIZA", "OpenModels": "open models", "LeeSettle": "Lee Sedol", "Ari's": "AI's",
                    "Kwen": "Qwen", "DOLI": "DALL-E", "Chad": "Chat"},
    "DowBQZC5vJ4": {"lag": "like", "VORIS": "voice", "Retating": "Rotating", "Olama": "Ollama", "Grok": "Groq", "AIS": "AIs"},
    "Tq5mx7OroIQ": {"one-trade": "one trades"},
}
SCIENCE_TAGS = "science explained, science, facts, space, physics, explained, shorts"
TAGS = {
    "KIVaNEfAhxY": "what if the sun disappeared, sun, space, solar system, science facts, astronomy, shorts",
    "Kq7hzPjYTa4": "black hole, falling into a black hole, event horizon, spaghettification, space, astronomy, physics, shorts",
    "KjLsL-wkKuc": "india 2050, india future, india population, isro, gaganyaan, india space station, shorts",
    "Jc1S0Nsr8hg": "history of ai, artificial intelligence, chatgpt, ai explained, future of ai, technology, shorts",
    "DowBQZC5vJ4": "jarvis, ai assistant, iron man jarvis, python, claude code, diy ai, voice assistant, shorts",
    "Tq5mx7OroIQ": "bhp vs torque, torque explained, horsepower, bikes, cars, superbike, engine, shorts",
    "qPiUeH29ZOo": "mariana trench, challenger deep, deep sea, ocean, mount everest, science facts, shorts",
}

# id, source video, from-words, to-words (or seconds), headline (| = new line), sub-line, title, hook line, pinned comment
JOBS = [
    ("SU1", "KIVaNEfAhxY", "The strange thing is", "that no longer exists.", "IF THE SUN|VANISHED...", "you wouldn't notice for 8 minutes",
     "If the Sun Vanished, You Wouldn't Notice for 8 Minutes #Shorts", "Why Earth would keep orbiting a Sun that's already gone.",
     "Did you know light from the Sun is 8 minutes old? 👇"),
    ("SU2", "KIVaNEfAhxY", "Then, at 8 minutes", "what happened to ours.", "THE SKY WOULD|GO BLACK", "all at once",
     "What You'd See the Moment the Sun's Light Runs Out #Shorts", "The Moon goes out first. Jupiter shines for another hour.",
     "Which would scare you more: the dark or the cold? 👇"),
    ("SU3", "KIVaNEfAhxY", "The real survivors", "on a planet with no sun.", "WHO SURVIVES|WITHOUT THE SUN?", "(not us)",
     "If the Sun Disappeared, These Would Survive #Shorts", "Life that never needed sunlight in the first place.",
     "Would you rather live underground or under the ice? 👇"),
    ("SU4", "KIVaNEfAhxY", "Over millions of years", "drifting between the stars.", "THE AIR WOULD|FALL AS SNOW", "Earth, without the Sun",
     "Without the Sun, Earth's Air Would Fall as Snow #Shorts", "Minus 240 degrees, and the atmosphere freezes.",
     "What should we imagine next? 👇"),
    ("BH1", "Kq7hzPjYTa4", "What you see isn't really a hole.", "the back of your own head.", "YOU COULD SEE THE|BACK OF YOUR HEAD", "near a black hole",
     "Near a Black Hole, You Could See the Back of Your Own Head #Shorts", "Light bends so much it can travel in a circle.",
     "Would you fly into a black hole if you could? 👇"),
    ("BH2", "Kq7hzPjYTa4", "Now, how you arrive matters.", "never actually see you cross.", "SPAGHETTIFICATION|IS REAL", "what a black hole does to you",
     "Spaghettification: What a Black Hole Does to Your Body #Shorts", "Physicists really do call it that.",
     "Small black hole or supermassive: which would you pick? 👇"),
    ("BH3", "Kq7hzPjYTa4", "And then, you cross.", "a minute or so.", "CROSSING THE|EVENT HORIZON", "no flash. no wall. no way back.",
     "What It's Like to Cross a Black Hole's Event Horizon #Shorts", "The singularity stops being a place and becomes your future.",
     "What do you think is at the bottom? 👇"),
    ("IN1", "KjLsL-wkKuc", "Start with people.", "will also grow older.", "INDIA IN 2050:|1.7 BILLION", "and then it starts to shrink",
     "India in 2050: 1.7 Billion People, Then Decline #Shorts", "What the UN projections actually say.",
     "Where will you be in 2050? 👇"),
    ("IN2", "KjLsL-wkKuc", "And India is reaching upward.", "almost routine.", "INDIA'S OWN|SPACE STATION", "and an Indian on the Moon by 2040",
     "India's Own Space Station and a Moon Landing by 2040 #Shorts", "Gaganyaan, Bharatiya Antariksh Station and the Moon.",
     "Would you go to space with ISRO? 👇"),
    ("AI1", "Jc1S0Nsr8hg", "Researchers predicted that human", "never follows the hype.", "AI'S FIRST|BIG FAILURE", "the AI winter",
     "AI's First Big Failure: The AI Winter #Shorts", "In the 1960s they said human-level AI was a generation away.",
     "Is today's AI hype different? 👇"),
    ("AI2", "Jc1S0Nsr8hg", "In November 2022", "so did governments.", "100 MILLION USERS|IN 2 MONTHS", "the day AI went mainstream",
     "ChatGPT Reached 100 Million Users in 2 Months #Shorts", "One of the fastest adoptions in history.",
     "When did you first use ChatGPT? 👇"),
    ("AI3", "Jc1S0Nsr8hg", "What comes next?", "these systems are doing.", "WHAT AI DOES|NEXT", "5 things experts expect",
     "What AI Will Do Next: 5 Things Experts Expect #Shorts", "Agents, robots, science, AI on your phone, and control.",
     "Which one are you most excited (or worried) about? 👇"),
    ("JV1", "DowBQZC5vJ4", "This is YOLO Jarvis", "how it came together.", "I BUILT MY|OWN JARVIS", "free, on a home laptop",
     "I Built My Own JARVIS (Free, Runs on My Laptop) #Shorts", "Voice, laptop control and my Android phone, built with Claude Code.",
     "What should my JARVIS do next? 👇"),
    ("JV2", "DowBQZC5vJ4", "Power", "and was refused.", "MY AI ONLY|OBEYS MY VOICE", "98% match vs 52% for an impostor",
     "My AI Assistant Only Obeys My Voice #Shorts", "A spoken passphrase plus a voiceprint before anything risky.",
     "Would you trust an AI with your laptop? 👇"),
    ("TQ1", "Tq5mx7OroIQ", "Every bike and car spec sheet", "That twist is torque.", "BHP vs TORQUE", "in 45 seconds",
     "BHP vs Torque in 45 Seconds #Shorts", "What the two numbers on every spec sheet really mean.",
     "Which matters more to you: torque or power? 👇"),
    ("TQ2", "Tq5mx7OroIQ", "Let's compare some typical machines.", "feels so savage.", "WHY SUPERBIKES|FEEL SAVAGE", "it's not the torque",
     "Why Superbikes Feel So Savage (It's Not the Torque) #Shorts", "Power-to-weight: 100 bhp per ton vs close to 1,000.",
     "What's your ride, and how much bhp per ton? 👇"),
    ("DP1", "qPiUeH29ZOo", 92.0, 110.0, "EVEREST WOULD|VANISH HERE", "10,935 m down",
     "Mount Everest Would Disappear in the Mariana Trench #Shorts", "And there'd still be 2 km of water above the summit.",
     "Would you dare to go down there? 👇"),
    ("DP2", "qPiUeH29ZOo", 30.0, 61.0, "DIVING TO|10,935 METRES", "watch the pressure climb",
     "Diving to the Deepest Place on Earth: 10,935 m #Shorts", "Sunlight gone by 1,000 m. Over 1,000 atmospheres at the bottom.",
     "How deep would you go before turning back? 👇"),
]


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def find(words, phrase, after=0.0, end=False):
    target = [norm(w) for w in phrase.split()]
    seq = [norm(w["w"]) for w in words]
    for i in range(len(seq) - len(target) + 1):
        if words[i]["a"] >= after and seq[i:i + len(target)] == target:
            return words[i + len(target) - 1]["b"] if end else words[i]["a"]
    raise SystemExit(f"phrase not found: {phrase!r}")


def source_folder(vid: str) -> Path:
    if vid == "qPiUeH29ZOo":
        return VIDEOS / "The-Deepest-Place-On-Earth"
    return SRC / vid


def main() -> None:
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    STAGE.mkdir(exist_ok=True)
    py = str(ROOT / ".venv" / "Scripts" / "python.exe")
    for job in JOBS:
        jid, vid, a, b, headline, sub, title, hook, pinned = job
        name = f"Short-{jid}-{re.sub(r'[^A-Za-z0-9]+', '-', title.replace('#Shorts', '')).strip('-')[:50]}"
        if only and jid != only:
            continue
        if (VIDEOS / name).exists():
            print(f"{jid}: already in Videos, skipped")
            continue
        src = source_folder(vid)
        if isinstance(a, str):
            words = json.loads((src / "words.json").read_text(encoding="utf-8"))
            for w in words:
                w["w"] = FIXES.get(vid, {}).get(w["w"], FIXES.get(vid, {}).get(w["w"].rstrip(".,?!"), w["w"]))
            start = max(0.0, find(words, a) - 0.15)
            end = find(words, b, after=start, end=True) + 0.5
            fixed = src / "words.json"
            fixed_copy = src / "words.fixed.json"
            fixed_copy.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
        else:
            start, end, fixed_copy = a, b, None
        out = STAGE / name
        if out.exists():
            shutil.rmtree(out)
        # make_short reads words.json if present; point it at the corrected copy for this run.
        restore = None
        if fixed_copy:
            restore = (src / "words.json").read_bytes()
            (src / "words.json").write_bytes(fixed_copy.read_bytes())
        try:
            subprocess.run([py, str(ROOT / "make_short.py"), str(src), "--start", f"{start:.2f}", "--end", f"{end:.2f}",
                            "--headline", headline, "--sub", sub, "--title", title, "--out", str(out), "--no-srt-file"],
                           check=True, stdout=subprocess.DEVNULL)
        finally:
            if restore is not None:
                (src / "words.json").write_bytes(restore)
        url = f"https://youtu.be/{vid}"
        md = f"""# YouTube Metadata: {title}

Video file: `short.mp4` (1080x1920 vertical, {end - start:.0f} s, captions burned in; cut from {url})

## Title (pick one)
1. {title}  (recommended)

## Description
{hook}

Full video: {FULL[vid]}
{url}

Subscribe for more big questions, explained.

#Shorts #Science #Explained

## Tags
{TAGS.get(vid, SCIENCE_TAGS)}

## Settings
- Category: Science & Technology
- Audience: Not made for kids
- Altered or synthetic content: Yes (AI-generated voice)
- Language: English
- Default comments: On

## Pinned comment (suggested)
{pinned} Full video: {url}
"""
        (out / "youtube-metadata.md").write_text(md, encoding="utf-8")
        shutil.move(str(out), str(VIDEOS / name))
        print(f"{jid}: {end - start:4.1f}s -> Videos/{name}", flush=True)


if __name__ == "__main__":
    main()
