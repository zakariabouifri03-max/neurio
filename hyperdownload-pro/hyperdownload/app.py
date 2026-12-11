"""Application bootstrap: logging, database, controller and the main window."""
from __future__ import annotations

import logging
import logging.handlers
import sys
import traceback

from PySide6.QtWidgets import QApplication, QMessageBox

from hyperdownload.config import APP_ID, APP_NAME, APP_VERSION, Settings, data_dir
from hyperdownload.db import Store


def _setup_logging() -> None:
    log_dir = data_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(log_dir / "app.log", maxBytes=2_000_000,
                                                   backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)


def _install_excepthook() -> None:
    def hook(exc_type, exc, tb):
        logging.getLogger("hyperdownload").error(
            "Unhandled exception:\n%s", "".join(traceback.format_exception(exc_type, exc, tb)))
        try:
            QMessageBox.critical(None, APP_NAME, f"An unexpected error occurred:\n{exc}\n\n"
                                 f"Details were written to the log file.")
        except Exception:  # noqa: BLE001
            pass
    sys.excepthook = hook


def _set_windows_identity() -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{APP_ID}.{APP_VERSION}")
        except Exception:  # noqa: BLE001
            pass


def main(argv: list[str] | None = None) -> int:
    _setup_logging()
    _install_excepthook()
    _set_windows_identity()
    app = QApplication(sys.argv if argv is None else argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("HyperDownload")
    app.setQuitOnLastWindowClosed(True)

    from hyperdownload.ui.main_window import MainWindow, apply_dark_title_bar
    from hyperdownload.ui.controller import DownloadController
    from hyperdownload.ui.icons import logo_pixmap
    from hyperdownload.ui.theme import apply_theme, set_palette
    from PySide6.QtGui import QIcon

    store = Store(data_dir() / "hyperdownload.db")
    settings = Settings.from_dict(store.kv_get("settings", None))
    set_palette(settings.theme)
    apply_theme(app)
    app.setWindowIcon(QIcon(logo_pixmap(64)))
    controller = DownloadController(store, settings)
    window = MainWindow(controller)
    window.show()
    apply_dark_title_bar(window)
    try:
        return app.exec()
    finally:
        store.close()
