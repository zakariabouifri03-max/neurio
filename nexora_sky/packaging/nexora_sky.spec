# PyInstaller spec for NEXORA-SKY.exe (run on Windows: pyinstaller packaging/nexora_sky.spec)
# Large model files are NOT bundled; they live in the user's models folder.
# -*- mode: python ; coding: utf-8 -*-
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

a = Analysis(
    [os.path.join(ROOT, "run_nexora_sky.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[],
    hiddenimports=["PySide6.QtSvg"],
    excludes=["tkinter", "matplotlib", "torch", "tensorflow"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="NEXORA-SKY",
    console=False,            # no terminal window
    upx=False,
    disable_windowed_traceback=False,
    icon=os.path.join(ROOT, "assets", "nexora.ico") if os.path.exists(os.path.join(ROOT, "assets", "nexora.ico")) else None,
)
