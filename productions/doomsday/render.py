"""Render a scene page to a video, frame by frame, at an exact frame rate.

    python render.py scene1 --seconds 12 [--fps 30] [--size 3840x2160] [--preview 2,6,10]

Each page in web/ exposes:  window.setup(width, height) -> Promise,  window.frame(t) -> Promise<dataURL>
(the page composites its WebGL canvas and its 2D overlay into one JPEG). Frames go straight into FFmpeg.
"""

import argparse
import base64
import functools
import http.server
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
WEB = HERE / "web"
OUT = HERE / "renders"


def ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    for p in Path.home().glob("AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe"):
        return str(p)
    sys.exit("FFmpeg not found")


def serve() -> int:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    handler = functools.partial(Quiet, directory=str(WEB))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("scene")
    ap.add_argument("--seconds", type=float, required=True)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--size", default="3840x2160")
    ap.add_argument("--preview", help="only save stills at these times, e.g. 1,5,9")
    args = ap.parse_args()
    w, h = map(int, args.size.split("x"))
    OUT.mkdir(exist_ok=True)
    port = serve()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=[
            "--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader",
            "--disable-background-timer-throttling", "--disable-renderer-backgrounding"])
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.on("console", lambda m: print("  [page]", m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: print("  [page error]", e))
        page.goto(f"http://127.0.0.1:{port}/{args.scene}.html")
        page.wait_for_function("window.setup !== undefined", timeout=30000)
        info = page.evaluate(f"window.setup({w}, {h})")
        print(f"  {args.scene}: {info}", flush=True)

        if args.preview:
            for t in [float(x) for x in args.preview.split(",")]:
                data = page.evaluate(f"window.frame({t})")
                path = OUT / f"{args.scene}_{t:05.1f}.jpg"
                path.write_bytes(base64.b64decode(data.split(",", 1)[1]))
                print(f"  wrote {path.name}")
            browser.close()
            return

        target = OUT / f"{args.scene}.mp4"
        enc = subprocess.Popen([ffmpeg(), "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(args.fps),
                                "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "14",
                                "-pix_fmt", "yuv420p", str(target)], stdin=subprocess.PIPE)
        n = round(args.seconds * args.fps)
        t0 = time.time()
        for i in range(n):
            data = page.evaluate(f"window.frame({i / args.fps})")
            enc.stdin.write(base64.b64decode(data.split(",", 1)[1]))
            if i % (args.fps * 2) == 0 or i == n - 1:
                el = time.time() - t0
                print(f"  frame {i + 1}/{n}  {(i + 1) / max(el, 0.01):.1f} fps  eta {el / (i + 1) * (n - i - 1):.0f}s", flush=True)
        enc.stdin.close()
        enc.wait()
        browser.close()
        print(f"  wrote {target}")


if __name__ == "__main__":
    main()
