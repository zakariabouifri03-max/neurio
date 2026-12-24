"""Screenshot capture (mss). Cross-platform; requires a display to actually work."""
from __future__ import annotations

try:
    import mss
    _HAS_MSS = True
except Exception:  # pragma: no cover
    _HAS_MSS = False


def screenshot_available() -> bool:
    return _HAS_MSS


def capture_screenshot(path: str) -> tuple[bool, str]:
    if not _HAS_MSS:
        return False, path
    try:
        with mss.mss() as sct:
            sct.shot(output=path)
        return (True, path) if __import__("os").path.isfile(path) else (False, path)
    except Exception:
        return False, path
