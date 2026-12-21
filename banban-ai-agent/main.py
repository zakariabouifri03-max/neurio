#!/usr/bin/env python3
"""BanBan AI Agent entry point.

Modes:
  python main.py                     desktop UI (Windows + PySide6)
  python main.py --cli "instruction" run one instruction headless, print result
  python main.py --doctor            report dependency/platform status
  python main.py --screenshot out.png  capture a screenshot to a file

Sensitive operations in CLI mode are denied unless --yes is passed
(use carefully: it approves deletions/terminal commands for that run).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# allow `python main.py` from any cwd
sys.path.insert(0, str(Path(__file__).resolve().parent))


def _doctor() -> int:
    from app.config import user_data_dir, workspace_dir
    from app.computer.driver import _load_pyautogui
    from app.browser.engine import playwright_available
    from app.security.credentials import keyring_available

    def line(name, ok, detail=""):
        print(f"  [{'OK ' if ok else 'MISS'}] {name}" + (f" — {detail}" if detail else ""))

    print(f"BanBan AI Agent — environment check (platform: {sys.platform}, python {sys.version.split()[0]})")
    try:
        import PySide6; line("PySide6 (UI)", True, PySide6.__version__)
    except Exception as e:
        line("PySide6 (UI)", False, str(e))
    try:
        import PIL; line("Pillow (screenshots)", True, PIL.__version__)
    except Exception as e:
        line("Pillow (screenshots)", False, str(e))
    pag = _load_pyautogui()
    line("pyautogui (mouse/keyboard)", pag is not None,
         "installed" if pag else "pip install pyautogui (dry-run mode is used until then)")
    ok, why = playwright_available()
    line("Playwright (browser)", ok, why if not ok else "installed (run 'python -m playwright install chromium' for browsers)")
    line("OS keyring (credential store)", keyring_available(),
         "" if keyring_available() else "keys will be kept in memory only this session")
    line("Data dir", True, str(user_data_dir()))
    line("Workspace", True, str(workspace_dir()))
    print("\nTip: `python main.py --cli \"create a python project called demo\"` works with zero config.")
    return 0


def _confirm_cli(title: str, description: str) -> bool:
    print(f"\n[permission] {title}\n  {description}")
    try:
        ans = input("  Allow? [y/N] ").strip().lower()
    except EOFError:
        return False
    return ans in ("y", "yes")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="banban", description="BanBan AI Agent")
    parser.add_argument("--cli", metavar="INSTRUCTION", help="run one instruction headless and exit")
    parser.add_argument("--doctor", action="store_true", help="print environment/dependency status")
    parser.add_argument("--screenshot", metavar="PATH", help="capture a screenshot to PATH and exit")
    parser.add_argument("--yes", action="store_true", help="auto-approve sensitive operations (CLI only)")
    parser.add_argument("--dry-run", action="store_true", help="simulate computer input instead of real input")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    from app.core.logging_setup import setup_logging
    setup_logging(verbose=args.verbose)

    if args.doctor:
        return _doctor()

    from app.config import Settings
    from app.factory import build_services

    settings = Settings.load()
    if args.dry_run:
        settings.computer_dry_run = True

    if args.screenshot:
        from app.computer.observation import take_screenshot
        try:
            shot = take_screenshot(save=False)
            Path(args.screenshot).write_bytes(shot["image_bytes"])
            print(f"Screenshot saved: {args.screenshot} ({shot['width']}x{shot['height']}, {shot['bytes']} bytes)")
            return 0
        except Exception as exc:
            print(f"Screenshot failed: {exc}", file=sys.stderr)
            return 1

    if args.cli:
        confirm = (lambda t, d: True) if args.yes else _confirm_cli
        svc = build_services(settings, confirm=confirm)
        try:
            # echo engine log events
            def _on_event(e):
                if e.type == "log":
                    print(f"  · {e.data.get('message','')}")
                elif e.type == "plan.ready":
                    for s in e.data.get("plan", []):
                        print(f"  plan: {s['title']} [{s['tool']}]")
            svc.bus.subscribe_all(_on_event)
            result = svc.engine.run(args.cli)
            print(f"\n=== {result.state.value} ===")
            print(result.final_text)
            if result.error:
                print(f"\nError: {result.error}")
            return 0 if result.state.value == "COMPLETED" else 2
        finally:
            svc.close()

    # ---- desktop UI -------------------------------------------------------
    try:
        from PySide6.QtWidgets import QApplication
    except Exception as exc:
        print("PySide6 is required for the desktop UI. Install dependencies:\n"
              "  pip install -r requirements.txt\n"
              f"Import error: {exc}", file=sys.stderr)
        return 1
    from app.ui.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    app.setApplicationName("BanBan AI Agent")
    app.setOrganizationName("BanBan")
    svc = build_services(settings)
    window = MainWindow(svc)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
