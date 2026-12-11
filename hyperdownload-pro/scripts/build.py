"""Build pipeline: run tests, create HyperDownloadPro.exe with PyInstaller, then optionally the installer.

Usage (Windows, from the project folder):
    py -3 -m pip install -r requirements-dev.txt
    py -3 scripts/build.py                # tests + EXE
    py -3 scripts/build.py --installer    # also run Inno Setup (iscc.exe must be installed)
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def run(cmd: list[str]) -> None:
    print("\n>>", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--installer", action="store_true", help="also build the Inno Setup installer")
    args = parser.parse_args()

    if not args.skip_tests:
        run([sys.executable, "-m", "pytest", "-q", "tests"])
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "HyperDownloadPro.spec"])
    exe = DIST / "HyperDownloadPro.exe"
    if not exe.exists():
        print("EXE was not produced", file=sys.stderr)
        return 1
    print(f"\nBuilt {exe} ({exe.stat().st_size / 1_048_576:.1f} MB)")
    run([str(exe), "--self-test"])  # the packaged engine must pass its own end-to-end check
    portable = DIST / "HyperDownloadPro-portable.zip"
    with zipfile.ZipFile(portable, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(exe, "HyperDownloadPro/HyperDownloadPro.exe")
        zf.write(ROOT / "README.md", "HyperDownloadPro/README.md")
    print(f"Portable package: {portable}")

    if args.installer:
        iscc = shutil.which("iscc") or shutil.which("ISCC")
        if not iscc:
            for candidate in (r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
                              r"C:\Program Files\Inno Setup 6\ISCC.exe"):
                if Path(candidate).exists():
                    iscc = candidate
                    break
        if not iscc:
            print("Inno Setup compiler (ISCC.exe) not found; install Inno Setup 6 and rerun.", file=sys.stderr)
            return 2
        run([iscc, str(ROOT / "installer" / "HyperDownloadPro.iss")])
        print("Installer written to installer/Output/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
