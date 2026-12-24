"""Desktop UI tests.

The PySide6 UI needs the system OpenGL library (libGL.so.1). On hosts without it
the UI tests are skipped with that reason - they are NOT counted as passing.
"""
import ast
import importlib.util
import pathlib
import py_compile

import pytest

DESKTOP = pathlib.Path(__file__).resolve().parents[1] / "desktop"


def test_desktop_sources_compile():
    for f in DESKTOP.rglob("*.py"):
        py_compile.compile(str(f), doraise=True)


def test_desktop_widgets_referenced_exist():
    # main_window imports widgets that must exist on disk
    src = (DESKTOP / "main_window.py").read_text(encoding="utf-8")
    for mod in ("chat_panel", "task_panel", "monitor_panel"):
        assert f"from .widgets.{mod} import" in src
        assert (DESKTOP / "widgets" / f"{mod}.py").is_file()


def _qt_ok():
    try:
        from PySide6.QtWidgets import QApplication  # noqa: F401
        from PySide6.QtGui import QPixmap  # noqa: F401
        return True, ""
    except Exception as exc:  # ImportError for libGL etc.
        return False, str(exc)


_OK, _WHY = _qt_ok()
qt = pytest.mark.skipif(not _OK, reason=f"PySide6 GUI libraries unavailable: {_WHY[:120]}")


@qt
def test_main_window_constructs_offscreen(ctx, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from nexora_sky.desktop.main_window import MainWindow
    w = MainWindow(ctx)
    assert w.nav.count() == 7
    w.close()
