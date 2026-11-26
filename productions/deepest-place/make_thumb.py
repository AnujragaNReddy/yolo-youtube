"""Thumbnail, 1280x720: the glowing Mariana hydromedusa (NOAA) on the left, bold title on the right."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
OUT = Path(r"D:\NAG-CODE\Videos\The-Deepest-Place-On-Earth\The_Deepest_Place_On_Earth_thumbnail.jpg")
W, H = 1280, 720
F = "C:/Windows/Fonts/bahnschrift.ttf"

src = Image.open(HERE / "renders" / "jelly_12.5.png").convert("RGB")
# Frame the jelly at the left third, a bit larger.
scale = 1.45
src = src.resize((int(src.width * scale / 1.5), int(src.height * scale / 1.5)), Image.LANCZOS)
jx, jy = int(0.44 * src.width), int(0.55 * src.height)          # jelly centre in the source frame
left, top = max(0, jx - int(W * 0.30)), max(0, min(src.height - H, jy - H // 2))
bg = src.crop((left, top, left + W, top + H))
bg = ImageEnhance.Brightness(bg).enhance(0.8)
bg = ImageEnhance.Contrast(bg).enhance(1.25)
bg = ImageEnhance.Color(bg).enhance(1.25)

# Glow: a blurred, brightened copy added on top.
glow = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(14))).enhance(1.9)
bg = Image.blend(bg, glow, 0.25)

# Darken the right side for the text, and vignette.
shade = Image.new("L", (W, H))
d = ImageDraw.Draw(shade)
for x in range(W):
    d.line([(x, 0), (x, H)], fill=int(255 * min(1, max(0, (x - 420) / 520)) * 0.82))
bg = Image.composite(Image.new("RGB", (W, H), (1, 4, 12)), bg, shade)
vig = Image.radial_gradient("L").resize((W, H)).point(lambda v: int(v * 0.75))
bg = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), bg, vig)

draw = ImageDraw.Draw(bg)


def text(xy, s, size, fill, weight="Bold", stroke=0, anchor="ra"):
    f = ImageFont.truetype(F, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    draw.text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0))


x = W - 48
text((x, 70), "THE DEEPEST", 104, (255, 255, 255), stroke=3)
text((x, 182), "PLACE ON EARTH", 92, (95, 212, 255), stroke=3)
draw.rectangle([x - 430, 300, x, 306], fill=(95, 212, 255))
text((x, 330), "10,935 m", 150, (255, 214, 120), stroke=4)
text((x, 494), "DEEPER THAN EVEREST", 52, (255, 255, 255), weight="SemiBold", stroke=2)
text((x, 560), "IS TALL", 52, (255, 255, 255), weight="SemiBold", stroke=2)
OUT.parent.mkdir(parents=True, exist_ok=True)
bg.save(OUT, quality=92)
print("wrote", OUT, OUT.stat().st_size // 1024, "KB")
