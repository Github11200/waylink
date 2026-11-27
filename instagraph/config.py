import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


DATA_DIR = Path(_env("WAYLINK_DATA", _env("INSTAGRAPH_DATA", str(ROOT / "data"))))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "graph.db"
SESSION_PATH = DATA_DIR / "session.json"
AVATAR_DIR = DATA_DIR / "avatars"
AVATAR_DIR.mkdir(exist_ok=True)

IG_USERNAME = _env("IG_USERNAME")
IG_PASSWORD = _env("IG_PASSWORD")
IG_SESSIONID = _env("IG_SESSIONID")

HOST = _env("HOST", "127.0.0.1")
PORT = int(_env("PORT", "8765"))
OPEN_BROWSER = _env("OPEN_BROWSER", "true").lower() in ("1", "true", "yes")


def _detect_browser() -> str | None:
    explicit = _env("BROWSER_PATH")
    if explicit:
        return explicit
    for name in ("chromium", "google-chrome-stable", "google-chrome", "chromium-browser", "brave", "brave-browser"):
        path = shutil.which(name)
        if path:
            return path
    if os.name == "nt":
        for root in (os.getenv("PROGRAMFILES"), os.getenv("PROGRAMFILES(X86)"), os.getenv("LOCALAPPDATA")):
            if root:
                for browser in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe",
                                "BraveSoftware/Brave-Browser/Application/brave.exe"):
                    path = Path(root) / browser
                    if path.is_file():
                        return str(path)
    return None


BROWSER_PATH = _detect_browser()


def browser_environment() -> dict[str, str]:
    """Recover the local desktop environment when started by a stripped-down runner."""
    env = dict(os.environ)
    if os.name != "posix" or not hasattr(os, "getuid"):
        return env
    runtime = Path(env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    if not runtime.is_dir() or runtime.stat().st_uid != os.getuid():
        return env
    env.setdefault("XDG_RUNTIME_DIR", str(runtime))
    if not env.get("WAYLAND_DISPLAY") and not env.get("DISPLAY"):
        displays = sorted(path for path in runtime.glob("wayland-*") if path.is_socket())
        if displays:
            env["WAYLAND_DISPLAY"] = displays[0].name
    if not env.get("DBUS_SESSION_BUS_ADDRESS") and (runtime / "bus").is_socket():
        env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={runtime / 'bus'}"
    return env
