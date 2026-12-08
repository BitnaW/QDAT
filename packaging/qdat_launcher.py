"""Starts the packaged QDAT app.

This is the entry point of the Windows build. It does not change the app: it
sets where data is kept, points the embedding model at the copy bundled with
the app (so QDAT runs offline), serves the built frontend from the same
server as the API, and opens the browser.

It also runs from a source checkout for testing:
    python packaging/qdat_launcher.py
"""

import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

APP_NAME = "QDAT"
PREFERRED_PORT = 8765

FROZEN = getattr(sys, "frozen", False)
# Files bundled by PyInstaller live in sys._MEIPASS; from source, next to this file.
BUNDLE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if not FROZEN:
    sys.path.insert(0, str(BUNDLE.parent / "code" / "backend"))


def data_folder() -> Path:
    """A folder the user can always write to, e.g. C:\\Users\\<name>\\AppData\\Local\\QDAT."""
    root = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    folder = Path(root) / APP_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def frontend_folder() -> Path:
    return BUNDLE / ("frontend" if FROZEN else "build/frontend")


def configure_environment() -> Path:
    data = data_folder()
    # Projects and their databases are saved next to this file.
    os.environ.setdefault("QDAT_DB_PATH", str(data / "qdat.db"))
    os.environ.setdefault("QDAT_EMBEDDING_MODEL", "minilm")
    model_cache = BUNDLE / ("hf" if FROZEN else "build/hf")
    if model_cache.is_dir():
        os.environ["HF_HOME"] = str(model_cache)
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
    return data


def qdat_already_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as response:
            return response.status == 200
    except OSError:
        return False


def free_port(preferred: int) -> int:
    for port in [preferred, *range(preferred + 1, preferred + 50)]:
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def open_browser_when_ready(url: str) -> None:
    def wait_and_open() -> None:
        for _ in range(600):  # loading the model can take a while on first start
            if qdat_already_running(int(url.rsplit(":", 1)[1])):
                webbrowser.open(url)
                print(f"QDAT is open at {url}")
                return
            time.sleep(0.5)

    threading.Thread(target=wait_and_open, daemon=True).start()


def build_app():
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles
    from starlette.exceptions import HTTPException

    from app.main import app

    frontend = frontend_folder()

    class SinglePageApp(StaticFiles):
        """Serve the built frontend; unknown paths such as /documents get index.html."""

        async def get_response(self, path, scope):
            try:
                return await super().get_response(path, scope)
            except HTTPException as error:
                if error.status_code != 404 or path.startswith("api/"):
                    raise
                return FileResponse(frontend / "index.html")

    # Mounted after every API route, so the API always takes precedence.
    app.mount("/", SinglePageApp(directory=frontend, html=True), name="frontend")
    return app


def main() -> None:
    if qdat_already_running(PREFERRED_PORT):
        webbrowser.open(f"http://127.0.0.1:{PREFERRED_PORT}")
        return
    data = configure_environment()
    port = free_port(PREFERRED_PORT)
    url = f"http://127.0.0.1:{port}"
    print("QDAT is starting. The first start can take up to a minute.")
    print(f"Your projects are saved in {data}")
    print("Keep this window open while you use QDAT. Close it to quit.\n")

    import uvicorn

    app = build_app()
    open_browser_when_ready(url)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
