"""Original score and sound design, generated with numpy (no samples, no licences needed).

    python audio.py  ->  audio/score.wav (48 kHz stereo, the full timeline)

Timeline (s): 0-12 hook (plunge hit at 10.0) | 12-30 trench | 30-62 descent (heartbeat, sonar, sub hum)
| 62-92 alien life (shimmer) | 92-110 Everest (swell, hit at 102.2) | 110-124 ending (end-card hit at 118.6).
"""

import json
import wave
from pathlib import Path

import numpy as np

SR = 48000
DUR = 124.0
HERE = Path(__file__).resolve().parent
rng = np.random.default_rng(7)
N = int(SR * DUR)
t = np.arange(N) / SR


def env(points):
    """Piecewise-linear envelope from [(time, level), ...]."""
    xs, ys = zip(*points)
    return np.interp(t, xs, ys)


def fft_lowpass(x, cutoff, width=0.3):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / cutoff) ** (2 / width))
    return np.fft.irfft(X, len(x))


def fft_bandpass(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= (1 / (1 + (lo / np.maximum(f, 1)) ** 4)) * (1 / (1 + (f / hi) ** 4))
    return np.fft.irfft(X, len(x))


def tone(freq, phase_mod=0.0):
    return np.sin(2 * np.pi * freq * t + phase_mod)


def pad(freqs, detune=0.15):
    """Warm pad: each note as a few slightly detuned sines with soft harmonics, slow movement."""
    out = np.zeros(N)
    for i, f in enumerate(freqs):
        lfo = 0.5 + 0.5 * np.sin(2 * np.pi * (0.05 + 0.013 * i) * t + i)
        for d in (-detune, 0, detune):
            out += (np.sin(2 * np.pi * (f + d) * t) + 0.3 * np.sin(2 * np.pi * 2 * (f + d) * t) + 0.12 * np.sin(2 * np.pi * 3 * (f + d) * t)) * (0.6 + 0.4 * lfo)
    return out / (len(freqs) * 3)


def hit(at, length=6.0, freq=42.0, noise=0.6):
    """Cinematic boom: a falling sub-bass sine plus a filtered noise burst."""
    out = np.zeros(N)
    i0 = int(at * SR)
    n = min(int(length * SR), N - i0)
    tt = np.arange(n) / SR
    f = freq * (1 + 1.5 * np.exp(-tt * 6))
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-tt * 0.9)
    nz = rng.standard_normal(n) * np.exp(-tt * 3.0) * noise
    out[i0:i0 + n] = body + nz
    return out


def ping(at, freq=1450.0, decay=1.6, echoes=3):
    out = np.zeros(N)
    for k in range(echoes + 1):
        i0 = int((at + k * 0.42) * SR)
        if i0 >= N:
            break
        n = min(int(3.5 * SR), N - i0)
        tt = np.arange(n) / SR
        amp = 0.5 ** k
        out[i0:i0 + n] += np.sin(2 * np.pi * freq * tt) * np.exp(-tt * decay) * amp * (1 - np.exp(-tt * 400))
    return out


def heartbeat(start, end, period=1.25):
    out = np.zeros(N)
    tt0 = start
    while tt0 < end:
        for off, a in ((0, 1.0), (0.22, 0.6)):
            i0 = int((tt0 + off) * SR)
            n = min(int(0.5 * SR), N - i0)
            tt = np.arange(n) / SR
            out[i0:i0 + n] += np.sin(2 * np.pi * 52 * tt) * np.exp(-tt * 14) * a
        tt0 += period
    return out


def shimmer(start, end, seed=3):
    """Glassy bell tones on a D minor pentatonic, scattered like bioluminescent flashes."""
    r = np.random.default_rng(seed)
    notes = [587.3, 698.5, 784.0, 880.0, 1046.5, 1174.7, 1396.9, 1568.0]
    out = np.zeros(N)
    tt0 = start
    while tt0 < end:
        f = r.choice(notes)
        i0 = int(tt0 * SR)
        n = min(int(4 * SR), N - i0)
        tt = np.arange(n) / SR
        bell = (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.76 * tt) + 0.2 * np.sin(2 * np.pi * f * 5.4 * tt))
        out[i0:i0 + n] += bell * np.exp(-tt * 1.4) * (0.4 + 0.6 * r.random())
        tt0 += 0.35 + r.random() * 0.9
    return out


def main():
    # --- underwater ambience: brown noise, filtered, slowly breathing
    brown = np.cumsum(rng.standard_normal(N))
    brown -= fft_lowpass(brown, 2.0)            # remove drift
    brown /= np.max(np.abs(brown))
    amb = fft_lowpass(brown, 380) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.07 * t))
    amb *= env([(0, 0.0), (9.8, 0.0), (10.2, 1.0), (30, 0.8), (40, 1.0), (62, 1.0), (92, 0.7), (110, 0.6), (122, 0.25), (124, 0)])

    # --- wind/space air for the opening, before the plunge
    air = fft_bandpass(rng.standard_normal(N), 300, 3000) * env([(0, 0), (1.5, 0.35), (9.5, 0.5), (10.0, 0), (124, 0)])

    # --- harmony: D minor family, low register; shifts per section
    dm = pad([73.42, 110.0, 146.83, 174.61])           # D2 A2 D3 F3
    dm9 = pad([73.42, 110.0, 164.81, 174.61, 220.0])    # with E (add9)
    deep = pad([55.0, 82.41, 110.0, 130.81])            # A1 E2 A2 C3 - darker
    bb = pad([58.27, 87.31, 116.54, 146.83])            # Bb - lift for the Everest reveal
    harm = (dm * env([(0, 0), (2, 0.35), (9.6, 0.6), (10.0, 0.1), (12, 0.45), (28, 0.5), (31, 0.0), (124, 0)])
            + dm9 * env([(0, 0), (12, 0), (14, 0.5), (29, 0.55), (32, 0.0), (62, 0), (64, 0.45), (90, 0.5), (93, 0), (124, 0)])
            + deep * env([(0, 0), (29, 0), (33, 0.6), (60, 0.75), (64, 0.3), (92, 0.25), (110, 0.4), (122, 0.2), (124, 0)])
            + bb * env([(0, 0), (92, 0), (96, 0.45), (101, 0.7), (103, 0.3), (110, 0.0), (124, 0)]))
    harm = fft_lowpass(harm, 1800)

    # --- rising tension into the plunge, and into the Everest drop
    riser_f = 60 + 400 * np.clip((t - 5) / 5, 0, 1) ** 2
    riser = np.sin(2 * np.pi * np.cumsum(riser_f) / SR) * env([(0, 0), (5, 0), (9.9, 0.25), (10.0, 0), (124, 0)])
    riser2_f = 70 + 300 * np.clip((t - 97) / 5, 0, 1) ** 2
    riser += np.sin(2 * np.pi * np.cumsum(riser2_f) / SR) * env([(0, 0), (97, 0), (102.1, 0.2), (102.2, 0), (124, 0)])

    hits = hit(10.0, 7, 40, 0.8) * 0.9 + hit(102.2, 7, 38, 0.5) * 0.8 + hit(118.6, 8, 34, 0.4) * 0.9 + hit(12.0, 4, 60, 0.2) * 0.3

    # Bubbles after the plunge: short rising chirps.
    bub = np.zeros(N)
    for _ in range(140):
        at = 10.05 + rng.random() * 1.8
        i0 = int(at * SR)
        n = int(0.06 * SR)
        tt = np.arange(n) / SR
        f0 = 500 + rng.random() * 1200
        bub[i0:i0 + n] += np.sin(2 * np.pi * (f0 + 9000 * tt) * tt) * np.exp(-tt * 70) * (0.3 + 0.7 * rng.random())

    pings = sum(ping(a) for a in [15.0, 21.5, 34.0, 39.0, 44.0, 49.5, 55.0, 60.5, 96.0, 111.0]) * 0.22
    pings += ping(26.0, 1100, 1.2, 4) * 0.18
    beat = heartbeat(33.0, 61.0, 1.25) * env([(0, 0), (33, 0.0), (36, 0.5), (55, 0.8), (60, 0.9), (61.5, 0), (124, 0)])
    beat += heartbeat(97.0, 102.0, 0.9) * 0.5
    hum = (tone(58.0) * 0.6 + tone(116.0) * 0.25 + tone(174.0) * 0.1) * env([(0, 0), (31, 0), (33, 0.12), (61, 0.12), (62, 0), (110, 0), (111, 0.1), (117, 0.02), (118, 0), (124, 0)])
    shim = shimmer(63.0, 90.0) * env([(0, 0), (63, 0), (66, 0.13), (88, 0.13), (91, 0), (124, 0)])
    shim += shimmer(113.0, 118.0, 5) * 0.05
    shim = fft_lowpass(shim, 6000)

    mono = (amb * 0.33 + air * 0.08 + harm * 0.55 + riser * 0.35 + hits * 0.9 + bub * 0.08 + pings + beat * 0.55 + hum + shim)

    # Stereo: a short decorrelated "room" on the pads and shimmer, mono centre for hits and voice-range content.
    wide = harm * 0.55 + shim + amb * 0.33
    d = int(0.017 * SR)
    left = mono + 0.25 * np.roll(wide, d)
    right = mono + 0.25 * np.roll(wide, -d)
    # Simple reverb tail: a few decaying echoes.
    for k, (dl, g) in enumerate([(0.083, 0.35), (0.131, 0.28), (0.197, 0.22), (0.293, 0.15), (0.41, 0.1)]):
        s = int(dl * SR)
        left[s:] += np.roll(wide, 0)[:-s] * g * (0.5 if k % 2 else 0.3)
        right[s:] += np.roll(wide, 0)[:-s] * g * (0.3 if k % 2 else 0.5)

    st = np.stack([left, right], axis=1)
    fade_in = np.clip(t / 0.5, 0, 1)[:, None]
    fade_out = np.clip((DUR - t) / 2.5, 0, 1)[:, None]
    st *= fade_in * fade_out
    st /= np.max(np.abs(st)) / 0.89
    out = HERE / "audio" / "score.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
    print("wrote", out)


if __name__ == "__main__":
    main()
