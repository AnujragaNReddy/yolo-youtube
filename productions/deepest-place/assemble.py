"""Final assembly: scenes + sonar inset + word-highlighted captions + narration over the ducked score.

    python assemble.py  ->  D:\\NAG-CODE\\Videos\\The-Deepest-Place-On-Earth\\The_Deepest_Place_On_Earth_4K.mp4 (+ .srt)
"""

import json
import subprocess
import wave
from pathlib import Path

import numpy as np

from render import ffmpeg

HERE = Path(__file__).resolve().parent
R = HERE / "renders"
A = HERE / "audio"
DEST = Path(r"D:\NAG-CODE\Videos\The-Deepest-Place-On-Earth")
NAME = "The_Deepest_Place_On_Earth"
SR = 48000
# When each narration line starts on the final timeline (s).
VO_AT = {1: 1.5, 2: 13.5, 3: 33.0, 4: 64.0, 5: 95.0, 6: 110.5}
DUR = 124.0


def decode(path: Path) -> np.ndarray:
    raw = subprocess.run([ffmpeg(), "-v", "error", "-i", str(path), "-af",
                          "highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=120,"
                          "equalizer=f=3200:t=q:w=1.2:g=2.5,equalizer=f=180:t=q:w=1:g=2",
                          "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def mix() -> Path:
    with wave.open(str(A / "score.wav")) as w:
        score = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32).reshape(-1, 2) / 32768
    n = int(DUR * SR)
    score = np.pad(score, ((0, max(0, n - len(score))), (0, 0)))[:n]
    voice = np.zeros(n, np.float32)
    duck = np.zeros(n, np.float32)
    for i, at in VO_AT.items():
        v = decode(A / f"vo{i}.mp3")
        s = int(at * SR)
        voice[s:s + len(v)] += v[: n - s]
        duck[max(0, s - int(0.3 * SR)):s + len(v) + int(0.4 * SR)] = 1
    # Smooth the ducking envelope (300 ms) and pull the score down ~8 dB under the voice.
    k = int(0.3 * SR)
    duck = np.convolve(duck, np.ones(k) / k, mode="same")
    gain = 1 - duck * (1 - 10 ** (-8 / 20))
    voice /= max(np.max(np.abs(voice)), 1e-6)
    # A touch of room on the voice: two quiet early reflections.
    room = voice.copy()
    for d, g in ((0.031, 0.12), (0.067, 0.08)):
        s = int(d * SR)
        room[s:] += voice[:-s] * g
    out = score * gain[:, None] * 0.55 + room[:, None] * 0.82
    out /= np.max(np.abs(out)) / 0.95
    path = A / "final_mix.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((out * 32767).astype(np.int16).tobytes())
    return path


def ts(s: float) -> str:
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h}:{m:02}:{s % 60:05.2f}"


def srt_ts(s: float) -> str:
    return f"{int(s // 3600):02}:{int(s % 3600 // 60):02}:{int(s % 60):02},{int(round(s % 1 * 1000)):03}"


def captions() -> tuple[Path, Path]:
    lines = json.load(open(A / "words.json", encoding="utf-8"))
    chunks = []  # (start, end, [(word, start, end)])
    for line in lines:
        base = VO_AT[line["scene"]]
        words = [(w["w"], base + w["t"], base + w["t"] + w["d"]) for w in line["words"]]
        # Re-attach punctuation from the script text (word boundaries come without it).
        script = line["text"].replace("...", "…").split()
        if len(script) == len(words):
            words = [(script[i].replace("…", "..."), a, b) for i, (_, a, b) in enumerate(words)]
        cur = []
        for w in words:
            cur.append(w)
            if len(cur) >= 5 or w[0].endswith((".", ",", "?", "...")):
                chunks.append(cur); cur = []
        if cur:
            chunks.append(cur)
    ass = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 3840", "PlayResY: 2160", "WrapStyle: 2", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
           "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           "Style: Cap,Bahnschrift,104,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,1,0,1,5,3,2,200,200,96,1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    srt, n = [], 0
    for ci, ch in enumerate(chunks):
        start = ch[0][1]
        nxt = chunks[ci + 1][0][1] if ci + 1 < len(chunks) else ch[-1][2] + 1.0
        end = min(ch[-1][2] + 0.6, nxt)
        for wi, (w, a, b) in enumerate(ch):
            wa = a if wi else start
            wb = ch[wi + 1][1] if wi + 1 < len(ch) else end
            txt = " ".join(("{\\c&HFFD64F&}" + x + "{\\c&HFFFFFF&}") if j == wi else x for j, (x, _, _) in enumerate(ch))
            fade = "{\\fad(120,0)}" if wi == 0 else ""
            ass.append(f"Dialogue: 0,{ts(wa)},{ts(wb)},Cap,,0,0,0,,{fade}{txt}")
        n += 1
        srt.append(f"{n}\n{srt_ts(start)} --> {srt_ts(end)}\n{' '.join(w for w, _, _ in ch)}\n")
    ap, sp = HERE / "captions.ass", DEST / f"{NAME}.srt"
    ap.write_text("\n".join(ass) + "\n", encoding="utf-8")
    DEST.mkdir(parents=True, exist_ok=True)
    sp.write_text("\n".join(srt), encoding="utf-8")
    return ap, sp


def main() -> None:
    audio = mix()
    ass, srt = captions()
    print("mixed audio and captions", flush=True)
    ff = ffmpeg()
    inputs = []
    for s in range(1, 7):
        inputs += ["-i", str(R / f"scene{s}.mp4")]
    inputs += ["-i", str(HERE / "footage" / "sonar.ogv"), "-i", str(audio)]
    ass_arg = str(ass).replace("\\", "/").replace(":", "\\:")
    fonts = "C\\:/Windows/Fonts"
    graph = (
        "[0:v][1:v][2:v][3:v][4:v][5:v]concat=n=6:v=1:a=0[base];"
        # Real NOAA sonar data as an inset during the trench scene (21-28 s).
        "[6:v]fps=30,scale=1260:-2:flags=lanczos,setpts=PTS-STARTPTS+21/TB,"
        "pad=iw+12:ih+12:6:6:color=0x4fd6ff,format=yuva420p,fade=t=in:st=21:d=0.5:alpha=1,fade=t=out:st=27.4:d=0.6:alpha=1[son];"
        "[base][son]overlay=x=150:y=H-h-330:enable='between(t,21,28)':eof_action=pass[v1];"
        "[v1]drawtext=fontfile='C\\:/Windows/Fonts/bahnschrift.ttf':text='REAL SONAR DATA · NOAA OKEANOS EXPLORER':"
        "x=156:y=H-330-852-70:fontsize=40:fontcolor=0xbfeaff:enable='between(t,21.4,27.6)'[v2];"
        f"[v2]subtitles='{ass_arg}':fontsdir='{fonts}'[v]"
    )
    out = DEST / f"{NAME}_4K.mp4"
    subprocess.run([ff, "-y", "-v", "error", "-stats", *inputs, "-filter_complex", graph, "-map", "[v]", "-map", "7:a",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-level", "5.1",
                    "-pix_fmt", "yuv420p", "-r", "30", "-g", "60", "-bf", "2",
                    "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-movflags", "+faststart", "-t", str(DUR), str(out)],
                   check=True)
    print("wrote", out, flush=True)


if __name__ == "__main__":
    main()
