"""Render each <svg class=logo> in logos.html to an 800x800 PNG, plus a preview sheet showing each one as YouTube
crops it (a circle) at large, medium and tiny sizes."""
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 800, "height": 2400})
    page.goto((HERE / "logos.html").as_uri())
    page.wait_for_timeout(500)
    ids = page.eval_on_selector_all("svg.logo", "els => els.map(e => e.id)")
    for i in ids:
        page.locator(f"#{i}").screenshot(path=str(HERE / f"logo_{i}.png"))
    b.close()

# Preview: each logo as a circle at 400, 120 and 40 px on YouTube's dark and light backgrounds.
rows = []
for i in ids:
    im = Image.open(HERE / f"logo_{i}.png").convert("RGB")
    row = Image.new("RGB", (1000, 440), (15, 15, 15))
    for x0, size, bg in ((20, 400, (15, 15, 15)), (460, 120, (15, 15, 15)), (620, 120, (255, 255, 255)), (780, 40, (15, 15, 15)), (860, 40, (255, 255, 255))):
        tile = Image.new("RGB", (size + 20, size + 20), bg)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
        tile.paste(im.resize((size, size), Image.LANCZOS), (10, 10), mask)
        row.paste(tile, (x0, 10 if size == 400 else 150))
    ImageDraw.Draw(row).text((470, 30), f"Option {i}", fill=(230, 230, 230))
    rows.append(row)
sheet = Image.new("RGB", (1000, 440 * len(rows)))
for k, r in enumerate(rows):
    sheet.paste(r, (0, 440 * k))
sheet.save(HERE / "logo_preview.jpg", quality=90)
print("rendered", ids)
