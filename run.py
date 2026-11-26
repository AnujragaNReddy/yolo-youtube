"""Start yolo-youtube: python run.py   ->  http://127.0.0.1:8050

Uploads only run while this is open. Connect the channel first with: python connect.py
"""

import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv" / "Scripts" / "python.exe"
if VENV.exists() and Path(sys.executable).resolve() != VENV.resolve():
    import subprocess
    sys.exit(subprocess.call([str(VENV), str(Path(__file__).resolve()), *sys.argv[1:]]))

os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
PORT = int(os.getenv("PORT", "8050"))

if __name__ == "__main__":
    import uvicorn

    import server  # noqa: F401  - starts the uploader and the auto-upload watcher

    url = f"http://127.0.0.1:{PORT}"
    print(f"\n  yolo-youtube -> {url}\n  Watching {server.VIDEOS}\n"
          f"  Auto-upload: {'ON (private)' if server.settings()['auto_upload'] else 'off'}\n", flush=True)
    if "--no-browser" not in sys.argv:
        threading.Thread(target=lambda: (time.sleep(1.5), webbrowser.open(url)), daemon=True).start()
    uvicorn.run(server.app, host="127.0.0.1", port=PORT, log_level="warning")
