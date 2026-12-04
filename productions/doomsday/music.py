"""Original score for the Doomsday prediction video, timed from web/timeline.json. numpy only.
Ticking clock under the hook, low pulsing minor-key strings, a boom on every prediction sting, a swell when the
three universes merge, a hushed bed for the science part, and a final hit."""
import json
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TL = json.load(open(HERE / "web" / "timeline.json", encoding="utf-8"))
SR = 48000
DUR = TL["total"]
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(11)
S = {s["id"]: s for s in TL["sections"]}


def cue(sid, phrase):
    want = [w.lower().strip(".,?!:'\"") for w in phrase.split()]
    ws = S[sid]["words"]
    for i in range(len(ws) - len(want) + 1):
        if [w["w"].lower().strip(".,?!:'\"") for w in ws[i:i + len(want)]] == want:
            return ws[i]["a"]
    return S[sid]["start"]


def env(points):
    xs, ys = zip(*sorted(points))
    return np.interp(t, xs, ys)


def lp(x, cutoff, order=2.0):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / cutoff) ** (2 * order))
    return np.fft.irfft(X, len(x))


def saw_pad(freqs, detune=0.25):
    out = np.zeros(N)
    for i, f in enumerate(freqs):
        for d in (-detune, 0, detune):
            ph = (f + d) * t + 0.13 * i
            out += 2 * (ph - np.floor(ph + 0.5))
    return out / (len(freqs) * 3)


def hit(at, length=6.0, freq=40.0, noise=0.5):
    out = np.zeros(N); i0 = int(at * SR); n = min(int(length * SR), N - i0)
    if n <= 0:
        return out
    tt = np.arange(n) / SR
    f = freq * (1 + 1.4 * np.exp(-tt * 7))
    out[i0:i0 + n] = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 1.0) + rng.standard_normal(n) * np.exp(-tt * 4) * noise
    return out


def tick(start, end, period=1.0):
    out = np.zeros(N); x = start
    while x < end:
        i0 = int(x * SR); n = int(0.05 * SR)
        if i0 + n < N:
            tt = np.arange(n) / SR
            out[i0:i0 + n] += np.sin(2 * np.pi * 2600 * tt) * np.exp(-tt * 160) + 0.5 * np.sin(2 * np.pi * 1300 * tt) * np.exp(-tt * 120)
        x += period
    return out


def pulse(start, end, period=0.5, freq=55):
    out = np.zeros(N); x = start
    while x < end:
        i0 = int(x * SR); n = int(0.4 * SR)
        if i0 + n < N:
            tt = np.arange(n) / SR
            out[i0:i0 + n] += np.sin(2 * np.pi * freq * tt) * np.exp(-tt * 9)
        x += period
    return out


def riser(end, length=3.0, f0=80, f1=900):
    out = np.zeros(N); i1 = int(end * SR); n = int(length * SR); i0 = max(0, i1 - n)
    tt = np.linspace(0, 1, i1 - i0)
    f = f0 + (f1 - f0) * tt ** 2
    out[i0:i1] = (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.5 + lp(rng.standard_normal(i1 - i0), 4000)[:i1 - i0] * 0.6) * tt ** 2
    return out


def main():
    hook, title = S["hook"]["start"], cue("hook", "This is Avengers")
    sci0, sci1 = S["science"]["start"], S["science"]["end"]
    merge = cue("universes", "Which, if")
    # Harmony: D minor -> Bb -> A (tension), low strings.
    dm = saw_pad([73.42, 110.0, 146.83, 174.61])
    bb = saw_pad([58.27, 87.31, 116.54, 146.83])
    am = saw_pad([55.0, 82.41, 110.0, 130.81])
    sections = [s["start"] for s in TL["sections"]]
    chord_env = []
    for i, s0 in enumerate(sections):
        chord_env.append(s0)
    harm = np.zeros(N)
    for i, s in enumerate(TL["sections"]):
        e = env([(0, 0), (max(0, s["start"] - 1), 0), (s["start"] + 1, 1), (s["end"], 1), (s["end"] + 1.5, 0), (DUR, 0)])
        harm += [dm, bb, am][i % 3] * e
    hush = env([(0, 1), (sci0 - 1, 1), (sci0 + 1, 0.35), (sci1, 0.35), (sci1 + 1.5, 1), (DUR, 1)])
    harm = lp(harm * hush, 1100) * 0.5

    amb = lp(np.cumsum(rng.standard_normal(N)), 300); amb -= lp(amb, 1.5); amb /= np.max(np.abs(amb)) + 1e-9
    clock = tick(hook, title - 0.2) * env([(0, 0), (hook, 0.25), (title - 1, 0.45), (title, 0), (DUR, 0)])
    beats = pulse(S["doom"]["start"], S["universes"]["end"], 0.5, 52) * env([(0, 0), (S["doom"]["start"], 0.25), (S["comics"]["start"], 0.35), (merge, 0.55), (S["universes"]["end"], 0.2), (S["universes"]["end"] + 1, 0), (DUR, 0)])
    beats += pulse(S["p1"]["start"], S["p8"]["end"], 0.6, 49) * 0.22
    hits = hit(title, 7, 36, 0.6) * 1.0 + hit(merge + 3.0, 7, 34, 0.7) * 0.9 + hit(cue("comics", "God Emperor"), 6, 38, 0.4) * 0.7
    rise = riser(title, 3.5) * 0.35 + riser(merge + 3.0, 3.2) * 0.35
    for s in TL["sections"]:
        if s.get("sting"):
            hits += hit(s["sting"] + 0.15, 4.5, 44, 0.45) * 0.75
            rise += riser(s["sting"] + 0.15, 1.4, 200, 1400) * 0.18
    hits += hit(cue("p8", "Battleworld"), 7, 33, 0.6) * 0.9 + hit(TL["total"] - 6.5, 9, 30, 0.5) * 0.9
    # Science: glassy, quiet bells.
    bells = np.zeros(N); r = np.random.default_rng(4); x = sci0 + 1
    while x < sci1 - 1:
        f = r.choice([587.3, 698.5, 880.0, 1046.5, 1174.7]); i0 = int(x * SR); n = int(3 * SR); tt = np.arange(n) / SR
        bells[i0:i0 + n] += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2.76 * f * tt)) * np.exp(-tt * 1.5) * (0.4 + 0.6 * r.random())
        x += 0.6 + r.random() * 1.0
    mono = harm + amb * 0.12 + clock + beats * 0.6 + hits * 0.8 + rise + bells * 0.06
    wide = harm + bells * 0.06 + amb * 0.12
    d = int(0.019 * SR)
    L = mono + 0.3 * np.roll(wide, d); R = mono + 0.3 * np.roll(wide, -d)
    for k, (dl, g) in enumerate([(0.09, 0.3), (0.15, 0.24), (0.23, 0.18), (0.34, 0.12)]):
        s_ = int(dl * SR); L[s_:] += wide[:-s_] * g * (0.6 if k % 2 else 0.35); R[s_:] += wide[:-s_] * g * (0.35 if k % 2 else 0.6)
    st = np.stack([L, R], 1)
    st *= np.clip(t / 0.5, 0, 1)[:, None] * np.clip((DUR - t) / 3, 0, 1)[:, None]
    st /= np.max(np.abs(st)) / 0.89
    (HERE / "audio").mkdir(exist_ok=True)
    with wave.open(str(HERE / "audio" / "score.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype(np.int16).tobytes())
    print("score", DUR, "s")


if __name__ == "__main__":
    main()
