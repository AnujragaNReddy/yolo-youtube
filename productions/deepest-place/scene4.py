"""Scene 4 (30 s): real deep-sea life, NOAA footage (public domain), graded dark and cinematic, upscaled to 4K
with a slow drift, a small caption naming each animal and where it was filmed, cross-dissolves between shots.

    python scene4.py  ->  renders/scene4.mp4
"""

import subprocess
from pathlib import Path

from render import ffmpeg

HERE = Path(__file__).resolve().parent
F = HERE / "footage"
OUT = HERE / "renders"
SEG = OUT / "s4"
FONT = "C\\:/Windows/Fonts/bahnschrift.ttf"
XF = 0.6  # cross-dissolve length

# (file, start, length, caption line 1, caption line 2)
SHOTS = [
    ("deep_fish.webm", 12.2, 2.4, "", ""),
    ("marianas_jelly.webm", 9.6, 5.4, "HYDROMEDUSA", "~3,700 m · Mariana region · 2016"),
    ("ghost_octopod.webm", 0.8, 4.6, "GHOST-LIKE OCTOPOD", "Probably a species new to science · Hawaii · 2016"),
    ("medusa.webm", 8.4, 4.2, "CROSSOTA MILLSAE", "A deep-sea jelly · off Puerto Rico"),
    ("ctenophore.webm", 12.5, 4.4, "DUOBRACHIUM SPARKSAE", "A new species, named from this footage · off Puerto Rico"),
    ("red_animal.webm", 16.4, 4.2, "SWIMMING SEA CUCUMBER", "Enypniastes · Gulf of Mexico"),
    ("hohonu_dive7.webm", 8.2, 3.6, "CORALS AND BRITTLE STARS", "~2,000 m · Hawaii"),
    ("ghost_octopod.webm", 31.5, 5.5, "", ""),
]
TOTAL = 30.0


def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace(",", "\\,")


def main() -> None:
    SEG.mkdir(parents=True, exist_ok=True)
    ff = ffmpeg()
    parts = []
    for i, (name, start, length, cap1, cap2) in enumerate(SHOTS):
        out = SEG / f"shot{i}.mp4"
        drift = 1 if i % 2 else -1
        vf = [
            "fps=30",
            "scale=4224:2376:flags=lanczos",
            # Slow drift across the 10% overscan: a gentle camera move on every shot.
            f"crop=3840:2160:x='(iw-ow)/2+{drift}*(iw-ow)/2*(t/{length}-0.5)':y='(ih-oh)/2-(ih-oh)/4*(t/{length}-0.5)'",
            "eq=contrast=1.10:brightness=-0.035:saturation=1.08:gamma=0.95",
            "colorbalance=bs=0.06:bm=0.03:rs=-0.03",
            "vignette=angle=PI/4.2",
            "unsharp=5:5:0.6",
        ]
        if cap1:
            a = f"if(lt(t\\,0.6)\\,0\\,if(lt(t\\,1.2)\\,(t-0.6)/0.6\\,if(gt(t\\,{length - 1.0})\\,max(0\\,({length - 0.4}-t)/0.6)\\,1)))"
            vf.append(f"drawbox=x=170:y=1786:w=8:h=150:color=0x4fd6ff@1:t=fill:enable='between(t,0.6,{length - 0.4})'")
            vf.append(f"drawtext=fontfile='{FONT}':text='{esc(cap1)}':x=210:y=1790:fontsize=72:fontcolor=white:alpha='{a}'"
                      ":shadowcolor=black@0.7:shadowx=3:shadowy=3")
            vf.append(f"drawtext=fontfile='{FONT}':text='{esc(cap2)}':x=212:y=1880:fontsize=46:fontcolor=0xbfeaff:alpha='{a}'"
                      ":shadowcolor=black@0.7:shadowx=2:shadowy=2")
        vf.append("format=yuv420p")
        subprocess.run([ff, "-y", "-v", "error", "-ss", str(start), "-t", str(length), "-i", str(F / name), "-an",
                        "-vf", ",".join(vf), "-c:v", "libx264", "-preset", "medium", "-crf", "15", str(out)], check=True)
        parts.append((out, length))
        print(f"  shot {i} {name} {length}s", flush=True)

    # Cross-dissolve chain.
    inputs, chain, offset = [], "", 0.0
    for p, _ in parts:
        inputs += ["-i", str(p)]
    prev = "[0:v]"
    for i in range(1, len(parts)):
        offset += parts[i - 1][1] - XF
        label = f"[x{i}]"
        chain += f"{prev}[{i}:v]xfade=transition=fade:duration={XF}:offset={offset:.3f}{label};"
        prev = label
    chain += f"{prev}fade=t=in:st=0:d=0.6,fade=t=out:st={TOTAL - 0.8}:d=0.8,trim=0:{TOTAL},setpts=PTS-STARTPTS," \
             f"drawtext=fontfile='{FONT}':text='Footage\\: NOAA Office of Ocean Exploration and Research':x=w-tw-120:y=h-110" \
             f":fontsize=34:fontcolor=white@0.55[v]"
    subprocess.run([ff, "-y", "-v", "error", *inputs, "-filter_complex", chain, "-map", "[v]", "-c:v", "libx264",
                    "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-r", "30", str(OUT / "scene4.mp4")], check=True)
    print("  wrote", OUT / "scene4.mp4")


if __name__ == "__main__":
    main()
