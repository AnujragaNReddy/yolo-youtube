"""Thumbnail 1280x720: RDJ's CC BY-SA photo (credited in the description), green-tinted, with the title."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
OUT = HERE / "stage" / "Avengers-Doomsday-Story-Predictions" / "Avengers_Doomsday_Story_Predictions_thumbnail.jpg"
W, H = 1280, 720
F = "C:/Windows/Fonts/bahnschrift.ttf"

bg = Image.new("RGB", (W, H), (3, 10, 7))
d = ImageDraw.Draw(bg)
for y in range(H):  # green glow from the right
    pass
glow = Image.new("L", (W, H), 0)
ImageDraw.Draw(glow).ellipse((540, -200, 1500, 900), fill=120)
glow = glow.filter(ImageFilter.GaussianBlur(160))
bg = Image.composite(Image.new("RGB", (W, H), (20, 110, 60)), bg, glow)

# Photo: face on the left, green duotone, fading into the background.
ph = Image.open(HERE / "cast" / "Robert_Downey_Jr.jpg").convert("RGB")
ph = ph.resize((int(ph.width * 760 / ph.height * 1.12), int(760 * 1.12)), Image.LANCZOS)
ph = ph.crop(((ph.width - 640) // 2, 40, (ph.width - 640) // 2 + 640, 40 + H))
gray = ImageOps.grayscale(ImageEnhance.Contrast(ph).enhance(1.3))
tinted = ImageOps.colorize(gray, black=(0, 14, 6), mid=(40, 150, 85), white=(215, 255, 230))
ph = Image.blend(ph, tinted, 0.62)
mask = Image.new("L", (640, H), 255)
md = ImageDraw.Draw(mask)
for x in range(640):
    md.line([(x, 0), (x, H)], fill=int(255 * min(1, (640 - x) / 220)))
bg.paste(ph, (0, 0), mask)

draw = ImageDraw.Draw(bg)


def text(xy, s, size, fill, weight="Bold", stroke=4, anchor="la"):
    f = ImageFont.truetype(F, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    draw.text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0))


x = 600
text((x + 4, 70), "AVENGERS:", 70, (235, 245, 240))
text((x, 150), "DOOMSDAY", 126, (70, 240, 140), stroke=6)
text((x + 4, 320), "THE STORY", 92, (255, 255, 255))
text((x + 4, 420), "PREDICTED", 92, (255, 255, 255))
# Badge.
draw.rounded_rectangle((x + 4, 560, x + 430, 650), radius=45, fill=(255, 200, 97), outline=(0, 0, 0), width=4)
text((x + 217, 605), "8 THEORIES", 54, (20, 14, 0), stroke=0, anchor="mm")
OUT.parent.mkdir(parents=True, exist_ok=True)
bg.save(OUT, quality=92)
print("wrote", OUT, OUT.stat().st_size // 1024, "KB")
