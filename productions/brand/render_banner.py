"""Render banner.html to banner.jpg (2560x1440) and a preview of how each device crops it."""
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 2560, "height": 1440})
    page.goto((HERE / "banner.html").as_uri())
    page.wait_for_timeout(500)
    page.locator("#banner").screenshot(path=str(HERE / "banner.png"))
    b.close()

im = Image.open(HERE / "banner.png").convert("RGB")
im.save(HERE / "banner.jpg", quality=93)
# YouTube crops: TV = full 2560x1440, desktop = 2560x423 band, phone/safe = 1546x423 centre.
desk = im.crop((0, 508, 2560, 931))
safe = im.crop((507, 508, 2053, 931))
prev = Image.new("RGB", (1280, 720 + 211 + 211 + 40), (20, 20, 20))
prev.paste(im.resize((1280, 720)), (0, 0))
d = ImageDraw.Draw(prev)
d.rectangle((253, 254, 1026, 465), outline=(255, 80, 80), width=2)
prev.paste(desk.resize((1280, 211)), (0, 740))
prev.paste(safe.resize((773, 211)), (253, 971))
prev.save(HERE / "banner_preview.jpg", quality=88)
print("banner.jpg", (HERE / "banner.jpg").stat().st_size // 1024, "KB")
