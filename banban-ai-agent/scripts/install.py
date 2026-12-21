#!/usr/bin/env python3
"""One-command dependency + browser install for BanBan AI Agent.

Usage:  python scripts/install.py [--no-browser]
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd: list[str]) -> int:
    print("+", " ".join(cmd), flush=True)
    return subprocess.call(cmd)


def main() -> int:
    py = sys.executable
    rc = run([py, "-m", "pip", "install", "--upgrade", "pip"])
    rc |= run([py, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")])
    if "--no-browser" not in sys.argv:
        print("\nInstalling Chromium for Playwright (browser automation)…")
        rc |= run([py, "-m", "playwright", "install", "chromium"])
    print("\nDone. Run the app with:  python main.py")
    print("Check your setup anytime with:  python main.py --doctor")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
