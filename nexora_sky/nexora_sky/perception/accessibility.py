"""Windows UI Automation accessibility tree (REAL, guarded).

Builds a structured tree of the active window's controls using Microsoft UI
Automation via pywinauto / comtypes. Imported lazily so this module does not
break on non-Windows hosts. Used by the VISION agent as the top-priority
perception source on Windows.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


class AccessibilityTree:
    def __init__(self) -> None:
        try:
            import pywinauto  # noqa: F401
            import comtypes  # noqa: F401
            self._available = True
        except Exception:
            self._available = False

    def available(self) -> bool:
        return self._available

    def snapshot(self, title: str = "") -> Dict[str, Any]:
        if not self._available:
            return {"available": False, "reason": "pywinauto/comtypes not installed"}
        import pywinauto
        app = pywinauto.application.Application().connect(title_re=title or ".*")
        dlg = app.top_window()

        def walk(elem, depth: int = 6, cur: int = 0) -> Optional[Dict[str, Any]]:
            if cur > depth or elem is None:
                return None
            info = {
                "name": elem.element_info.name,
                "class": elem.element_info.class_name,
                "control": elem.element_info.control_type,
                "rect": list(elem.rectangle()) if hasattr(elem, "rectangle") else None,
            }
            try:
                info["children"] = [c for c in (walk(c, depth, cur + 1) for c in elem.children()) if c]
            except Exception:
                info["children"] = []
            return info

        tree = walk(dlg)
        return {"available": True, "tree": tree}
