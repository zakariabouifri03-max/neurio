# PyInstaller spec: one-file, windowed Windows executable.
# Build with:  python scripts/build.py   (or: pyinstaller --noconfirm HyperDownloadPro.spec)
# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_submodules

block_cipher = None
ROOT = os.path.abspath(".")

a = Analysis(
    ["run.py"],
    pathex=[ROOT],
    binaries=[],
    datas=[],
    hiddenimports=collect_submodules("aiohttp") + ["certifi", "psutil"],
    hookspath=[],
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "PySide6.QtWebEngineCore",
              "PySide6.QtWebEngineWidgets", "PySide6.QtQml", "PySide6.QtQuick",
              "PySide6.QtPdf", "PySide6.QtMultimedia"],
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="HyperDownloadPro",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=os.path.join(ROOT, "assets", "app.ico"),
    version=None,
)
