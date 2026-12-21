"""Screen observation: screenshots + window enumeration.

Screenshot backends (in order): pyautogui, mss (optional), PIL.ImageGrab.
Screenshots are downscaled to `max_width` before being shown/sent to a
vision model, keeping RAM and upload size low on entry-level hardware.
Window enumeration: pywinauto (Windows UIA) -> win32gui (Windows) ->
pyautogui.getAllWindows (cross-platform, where available) -> [] with an
honest note on unsupported platforms.
"""
from __future__ import annotations

import io
import logging
import platform
import subprocess
import time
from pathlib import Path

from ..config import user_data_dir
from ..core.errors import ToolError

log = logging.getLogger("banban.computer.observation")


def _capture_pil_image(max_width: int):
    """Return a PIL Image using the first available backend."""
    try:
        import pyautogui
        img = pyautogui.screenshot()
    except Exception:
        try:
            import mss  # optional
            with mss.mss() as sct:
                shot = sct.grab(sct.monitors[1])
                from PIL import Image
                img = Image.frombytes("RGB", shot.size, shot.rgb)
        except Exception:
            from PIL import ImageGrab  # Windows / macOS
            img = ImageGrab.grab()
    if max_width and img.width > max_width:
        ratio = max_width / img.width
        img = img.resize((max_width, int(img.height * ratio)))
    return img


def take_screenshot(max_width: int = 1280, save: bool = True) -> dict:
    """Capture, save (compressed PNG), and return metadata + path.
    Never raises the raw backend error without context."""
    try:
        img = _capture_pil_image(max_width)
    except Exception as exc:
        raise ToolError(
            f"Screenshot failed: {exc}. On Linux headless servers there is no display; "
            "on Windows this runs fine. Install pyautogui or Pillow if missing.",
            recoverable=False) from exc
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    data = buf.getvalue()
    out_path = None
    if save:
        shots = user_data_dir() / "screenshots"
        shots.mkdir(parents=True, exist_ok=True)
        out_path = shots / f"shot_{time.strftime('%Y%m%d_%H%M%S')}.png"
        out_path.write_bytes(data)
    return {"path": str(out_path) if out_path else None, "width": img.width,
            "height": img.height, "bytes": len(data), "image_bytes": data,
            "verified": len(data) > 0 and (out_path is None or out_path.is_file())}


def _windows_via_pywinauto() -> list[dict] | None:
    if platform.system() != "Windows":
        return None
    try:
        from pywinauto import Desktop
        desktop = Desktop(backend="uia")
        out = []
        for win in desktop.windows():
            try:
                rect = win.rectangle()
                out.append({"title": win.window_text(), "class": win.class_name(),
                            "handle": int(win.handle), "rect": [rect.left, rect.top, rect.right, rect.bottom],
                            "visible": bool(win.is_visible()), "enabled": bool(win.is_enabled())})
            except Exception:
                continue
        return out
    except Exception:
        return None


def _windows_via_win32() -> list[dict] | None:
    if platform.system() != "Windows":
        return None
    try:
        import win32gui

        def cb(hwnd, acc):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title:
                    l, t, r, b = win32gui.GetWindowRect(hwnd)
                    acc.append({"title": title, "class": win32gui.GetClassName(hwnd),
                                "handle": int(hwnd), "rect": [l, t, r, b],
                                "visible": True, "enabled": bool(win32gui.IsWindowEnabled(hwnd))})
            return True

        acc: list[dict] = []
        win32gui.EnumWindows(cb, acc)
        return acc
    except Exception:
        return None


def _windows_via_pyautogui() -> list[dict] | None:
    try:
        import pyautogui
        get_all = getattr(pyautogui, "getAllWindows", None)
        if get_all is None:
            return None
        out = []
        for w in get_all():
            out.append({"title": getattr(w, "title", ""), "left": getattr(w, "left", None),
                        "top": getattr(w, "top", None), "width": getattr(w, "width", None),
                        "height": getattr(w, "height", None)})
        return out
    except Exception:
        return None


def _windows_via_xwininfo_or_wmctrl() -> list[dict] | None:
    # Linux desktops with wmctrl installed.
    try:
        r = subprocess.run(["wmctrl", "-l"], capture_output=True, text=True, timeout=5)
        if r.returncode != 0:
            return None
        out = []
        for line in r.stdout.splitlines():
            parts = line.split(None, 3)
            if len(parts) == 4:
                out.append({"title": parts[3], "handle": parts[0], "desktop": parts[1]})
        return out
    except Exception:
        return None


def list_windows() -> dict:
    for name, fn in (("windows-uia", _windows_via_pywinauto),
                     ("win32", _windows_via_win32),
                     ("pyautogui", _windows_via_pyautogui),
                     ("wmctrl", _windows_via_xwininfo_or_wmctrl)):
        result = fn()
        if result is not None:
            return {"backend": name, "windows": result, "count": len(result), "verified": True}
    return {"backend": "none", "windows": [], "count": 0, "verified": False,
            "note": f"No window enumeration backend available on {platform.system()} here. "
                    "On Windows, BanBan uses UI Automation (pywinauto) automatically."}


def active_window_title() -> str:
    wins = list_windows()
    for w in wins.get("windows", []):
        if w.get("title"):
            return w["title"]
    return ""
