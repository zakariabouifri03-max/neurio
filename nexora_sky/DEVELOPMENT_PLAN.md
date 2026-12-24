# Development plan and phase status

Status key: **Done** = implemented and exercised by tests on Linux · **Code** =
implemented, not runnable/verified in this sandbox · **Open** = not started.

| Phase | Scope | Status |
|---|---|---|
| 1 Audit | Repository audit, `AUDIT.md`, architecture | Done |
| 2 Windows control engine | Unified control API; headless backend; Windows backend | Done (headless) · Code (Windows) |
| 3 Perception | Screenshot, OCR, accessibility tree | Done (screenshot) · Code (OCR / UIA, needs tesseract / Windows) |
| 4 Orchestration | Planner, Core, agent protocol, registry | Done |
| 5 Closed loop | Observe-plan-act-verify, recovery, pause/resume/cancel | Done (tests B–J) |
| 6 Model integration | Discovery, capability profiles, routing, GGUF/ONNX backends | Done (discovery, routing, offline) · Code (GGUF/ONNX inference, no model bundled) |
| 7 Memory and skills | SQLite memory, skills registry | Done |
| 8 Application support | Notepad, browser, VS Code profiles | Open — needs Windows desktop testing |
| 9 Desktop UI | PySide6 dark UI | Code (UI test skipped: libGL not available in sandbox) |
| 10 Security & reliability | Confirmation gates, protected folders, bounded recovery | Done (tests) |
| 11 Performance | CPU/RAM monitoring; Intel acceleration | Partial — monitoring done; Intel (OpenVINO) acceleration not implemented |
| 12 Release | PyInstaller spec, Inno Setup, build script | Code — EXE/installer NOT built (requires Windows) |

## Next steps
1. Run `scripts/build_windows.ps1` on Windows; execute tests A, D, E there.
2. Install pytesseract + Tesseract; verify `read_text` on real screenshots.
3. Add a local GGUF model; verify inference speed and `select_for_role` routing.
4. Add application profiles (Notepad, Chrome, Edge, VS Code) with measured interaction methods.
5. Run the desktop UI test where libGL is present.
6. Evaluation loop: record completed-task outcomes to memory and propose regression tests
   (no autonomous code rewriting; changes require user approval).
