"""Windows UI Automation helpers (pywinauto, UIA backend).

Preferred over coordinates: find elements by name/control-type and click
them semantically. Everything is guarded — on non-Windows or without
pywinauto these functions raise a clear ToolError instead of pretending.
"""
from __future__ import annotations

import platform

from ..core.errors import ToolError


def _desktop():
    if platform.system() != "Windows":
        raise ToolError("Windows UI Automation is only available on Windows.", recoverable=False)
    try:
        from pywinauto import Desktop
        return Desktop(backend="uia")
    except ImportError as exc:
        raise ToolError("pywinauto is not installed. Run: pip install pywinauto "
                        "(Windows only) to enable UI Automation selectors.", recoverable=False) from exc


def find_and_click(window_title_contains: str, element_name: str | None = None,
                   control_type: str | None = None, timeout_s: int = 5) -> dict:
    desktop = _desktop()
    win = desktop.window(title_re=f".*{window_title_contains}.*")
    win.wait("visible", timeout=timeout_s)
    spec = win.child_window(title=element_name) if element_name else win
    if control_type:
        spec = spec.child_window(control_type=control_type)
    el = spec.wrapper_object()
    el.click_input()
    return {"window": window_title_contains, "element": element_name,
            "control_type": control_type, "verified": True}


def list_elements(window_title_contains: str, limit: int = 50) -> dict:
    desktop = _desktop()
    win = desktop.window(title_re=f".*{window_title_contains}.*")
    win.wait("visible", timeout=5)
    elements = []
    for el in win.descendants()[:limit]:
        try:
            elements.append({"name": el.window_text(), "type": el.element_info.control_type,
                             "rect": [el.rectangle().left, el.rectangle().top,
                                      el.rectangle().right, el.rectangle().bottom]})
        except Exception:
            continue
    return {"window": window_title_contains, "elements": elements,
            "count": len(elements), "verified": True}


def launch_app(command: str, args: list[str] | None = None, wait_seconds: float = 1.5) -> dict:
    """Launch an application (all platforms, via subprocess.Popen detached)."""
    import subprocess
    import sys
    import time

    import shutil
    exe = shutil.which(command) or command
    cmd = [exe] + list(args or [])
    kwargs: dict = {}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)
    except FileNotFoundError as exc:
        raise ToolError(f"Could not find application '{command}'. Check the name/path "
                        f"(e.g. 'chrome', 'notepad', 'code').", recoverable=False) from exc
    time.sleep(wait_seconds)
    alive = proc.poll() is None
    return {"command": cmd, "pid": proc.pid, "running": alive,
            "verified": alive,
            "note": "" if alive else "Process exited immediately — it may have failed to start."}
