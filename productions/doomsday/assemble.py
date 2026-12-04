"""Doomsday video: rendered visuals + narration + ducked score + word-highlighted captions.
Writes into a staging folder (stage/) so auto-upload never sees a half-written video."""
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
A = HERE / "audio"
STAGE = HERE / "stage" / "Avengers-Doomsday-Story-Predictions"
NAME = "Avengers_Doomsday_Story_Predictions"
SR = 48000
TL = json.load(open(HERE / "web" / "timeline.json", encoding="utf-8"))
FF = str(next(Path.home().glob("AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe")))


def decode(path):
    raw = subprocess.run([FF, "-v", "error", "-i", str(path), "-af",
                          "highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=120,equalizer=f=3200:t=q:w=1.2:g=2.5,equalizer=f=170:t=q:w=1:g=2",
                          "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def mix():
    with wave.open(str(A / "score.wav")) as w:
        score = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32).reshape(-1, 2) / 32768
    n = int(TL["total"] * SR)
    score = np.pad(score, ((0, max(0, n - len(score))), (0, 0)))[:n]
    voice, duck = np.zeros(n, np.float32), np.zeros(n, np.float32)
    for s in TL["sections"]:
        v = decode(A / f"{s['id']}.mp3"); i = int(s["start"] * SR)
        voice[i:i + len(v)] += v[:n - i]
        duck[max(0, i - int(0.3 * SR)):i + len(v) + int(0.4 * SR)] = 1
    k = int(0.3 * SR); duck = np.convolve(duck, np.ones(k) / k, mode="same")
    gain = 1 - duck * (1 - 10 ** (-9 / 20))
    voice /= max(np.max(np.abs(voice)), 1e-6)
    room = voice.copy()
    for d, g in ((0.029, 0.11), (0.061, 0.07)):
        s_ = int(d * SR); room[s_:] += voice[:-s_] * g
    out = score * gain[:, None] * 0.6 + room[:, None] * 0.82
    out /= np.max(np.abs(out)) / 0.95
    p = A / "final_mix.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype(np.int16).tobytes())
    return p


def ts(s):
    return f"{int(s // 3600)}:{int(s % 3600 // 60):02}:{s % 60:05.2f}"


def srt_ts(s):
    return f"{int(s // 3600):02}:{int(s % 3600 // 60):02}:{int(s % 60):02},{int(round(s % 1 * 1000)):03}"


# Spoken forms in the narration -> how they should read on screen.
DISPLAY = {"eight two eight": "828", "six one six": "616", "one zero zero zero five": "10005", "M C U": "MCU",
           "W map": "WMAP", "twenty twenty seven": "2027", "twenty eleven": "2011", "December eighteenth": "December 18",
           "December eighteenth.": "December 18.", "Downey Junior": "Downey Jr.", "eighteenth,": "18,"}


def captions():
    narr = {n["id"]: n["text"] for n in json.load(open(HERE / "narration.json", encoding="utf-8"))}
    chunks = []
    for s in TL["sections"]:
        script = narr[s["id"]].split()
        words = [(w["w"], w["a"], w["b"]) for w in s["words"]]
        if len(script) == len(words):
            words = [(script[i], a, b) for i, (_, a, b) in enumerate(words)]
        cur = []
        for w in words:
            cur.append(w)
            if len(cur) >= 5 or w[0].endswith((".", ",", "?", ":")):
                chunks.append(cur); cur = []
        if cur:
            chunks.append(cur)
    ass = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 2560", "PlayResY: 1440", "WrapStyle: 2", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           "Style: Cap,Bahnschrift,74,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,-1,0,0,0,100,100,1,0,1,4,2,2,160,160,52,1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    srt = []

    def show(text):
        for a, b in DISPLAY.items():
            text = text.replace(a, b)
        return text

    for ci, ch in enumerate(chunks):
        start = ch[0][1]
        nxt = chunks[ci + 1][0][1] if ci + 1 < len(chunks) else ch[-1][2] + 1
        end = min(ch[-1][2] + 0.6, nxt)
        for wi, (w, a, b) in enumerate(ch):
            wa = a if wi else start
            wb = ch[wi + 1][1] if wi + 1 < len(ch) else end
            txt = " ".join(("{\\c&H8AE035&}" + x + "{\\c&HFFFFFF&}") if j == wi else x for j, (x, _, _) in enumerate(ch))
            ass.append(f"Dialogue: 0,{ts(wa)},{ts(wb)},Cap,,0,0,0,,{show(txt)}")
        srt.append(f"{len(srt) + 1}\n{srt_ts(start)} --> {srt_ts(end)}\n{show(' '.join(w for w, _, _ in ch))}\n")
    STAGE.mkdir(parents=True, exist_ok=True)
    (HERE / "captions.ass").write_text("\n".join(ass) + "\n", encoding="utf-8")
    (STAGE / f"{NAME}.srt").write_text("\n".join(srt), encoding="utf-8")
    return HERE / "captions.ass"


def main():
    audio = mix(); ass = captions()
    ass_arg = str(ass).replace("\\", "/").replace(":", "\\:")
    out = STAGE / f"{NAME}.mp4"
    subprocess.run([FF, "-y", "-v", "error", "-stats", "-i", str(HERE / "renders" / "doomsday.mp4"), "-i", str(audio),
                    "-vf", f"subtitles='{ass_arg}':fontsdir='C\\:/Windows/Fonts'", "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30", "-g", "60",
                    "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", "-t", str(TL["total"]), str(out)], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
