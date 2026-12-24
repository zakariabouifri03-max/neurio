"""NEXORA SKY desktop application (PySide6).

The package import is safe on any OS. The actual UI (which requires PySide6)
is only imported when ``run_app`` is called, so a headless/test environment that
lacks PySide6 can still use the full agent engine.
"""
from __future__ import annotations


def run_app(ctx=None, profile_dir: str = None) -> int:
    try:
        from .app import main
    except ImportError as exc:
        raise RuntimeError(
            "PySide6 is required for the desktop UI. Install with "
            "`pip install PySide6` (or the [ui] extra)."
        ) from exc
    return main(ctx=ctx, profile_dir=profile_dir)


def ui_available() -> bool:
    try:
        import PySide6  # noqa: F401
        return True
    except Exception:
        return False
