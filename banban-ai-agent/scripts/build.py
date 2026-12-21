#!/usr/bin/env python3
"""Build the Windows executable + (optional) Inno Setup installer.

Run ON WINDOWS (PyInstaller's bootloader is platform-specific — a .exe
cannot be produced on Linux/macOS):
    pip install -r requirements.txt
    python scripts/build.py            -> dist/BanBanAI/BanBanAI.exe (+ onedir zip)
    python scripts/build.py --onefile  -> dist/BanBanAI.exe (single file, slower start)
    python scripts/build.py --installer-> also builds installer/BanBanAI-Setup.exe if Inno Setup is installed

Outputs are written to dist/. The app itself is unchanged by packaging.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str], cwd: Path = ROOT) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(cwd), check=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--onefile", action="store_true")
    ap.add_argument("--installer", action="store_true")
    args = ap.parse_args()

    if sys.platform != "win32":
        print("ERROR: BanBan targets Windows. Build the .exe on Windows 11 with:\n"
              "  pip install -r requirements.txt\n  python scripts/build.py\n"
              "(PyInstaller cannot cross-compile a Windows .exe from Linux.)")
        return 1

    run([sys.executable, "-m", "pip", "install", "pyinstaller>=6.0"])
    spec = str(ROOT / "BanBanAI.spec")
    if args.onefile:
        run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
             "--onefile", "--windowed", "--name", "BanBanAI",
             "--icon", str(ROOT / "assets" / "icons" / "banban.ico"),
             str(ROOT / "main.py")])
        exe = ROOT / "dist" / "BanBanAI.exe"
        print(f"\nBuilt: {exe} ({exe.stat().st_size/1e6:.1f} MB)" if exe.exists() else "\nBuild finished; see dist/")
    else:
        run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", spec])
        bundle = ROOT / "dist" / "BanBanAI"
        exe = bundle / "BanBanAI.exe"
        print(f"\nBuilt: {exe} ({exe.stat().st_size/1e6:.1f} MB)" if exe.exists() else "\nBuild finished; see dist/")
        # zip the onedir bundle for easy distribution
        zip_base = ROOT / "dist" / "BanBanAI-windows-x64"
        if bundle.is_dir():
            shutil.make_archive(str(zip_base), "zip", root_dir=str(ROOT / "dist"), base_dir="BanBanAI")
            print(f"Archive: {zip_base}.zip")

    if args.installer:
        iscc = shutil.which("iscc") or r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
        if Path(iscc).exists():
            run([iscc, str(ROOT / "installer" / "BanBanAI.iss")])
            print("Installer: installer/Output/BanBanAI-Setup.exe")
        else:
            print("Inno Setup not found — install it from https://jrsoftware.org/isdl.php then re-run with --installer")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
