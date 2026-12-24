# Test report

Environment: Linux x86_64 sandbox, 2 vCPU, 3.8 GB RAM, Python 3.11.2, pytest.
Run: `cd nexora_sky && python -m pytest nexora_sky/tests`

## Result (latest run)
**34 passed, 4 skipped, 0 failed** (about 5 s).

Skipped tests are not counted as passing:
- Scenario A (Notepad), D (Chrome), E (VS Code) — require a Windows desktop with those apps.
- Desktop UI test — PySide6 needs `libGL.so.1`, which is absent here and cannot be installed without root.

## Scenario coverage (tests/test_scenarios.py)
| Test | Scenario | Result on Linux |
|---|---|---|
| A | Notepad types a sentence | Skipped (Windows only) |
| B | Create a folder in Documents | Passed |
| C | Find an existing file | Passed |
| D | Chrome navigates to a site | Skipped (Windows only) |
| E | VS Code project | Skipped (Windows only) |
| F | Write and run a Python program (real subprocess, checks stdout) | Passed |
| G | Multi-step: write → run → read result | Passed |
| H | Failed command is detected, not reported as success; recovery proposed | Passed |
| H2 | Missing file: recovery searches, does not fabricate a file | Passed |
| I | Pause stops progress; resume completes the task | Passed |
| J | Emergency STOP cancels within seconds and does not finish all steps | Passed |
| K | Task completes with network connections blocked | Passed |

Note: scenarios B, C, G operate inside the headless sandbox folder
(`<profile>/sandbox`), not the real `Documents` folder; on Windows the Windows backend
targets the real folder.

## Windows CI run (GitHub Actions, windows-latest)
The first Windows run exposed a real gap: writes to absolute paths such as `C:\etc` succeeded
because the backend does not confine absolute paths and the runner account is an administrator.
Fixed by a hard deny for operating-system folders in `SecurityPolicy`
(`test_system_folder_write_denied_by_policy`). Other Windows-only failures were test assumptions
(the pytest temp folder lies inside the protected AppData folder; the GUI test checked the wrong
platform string) and were corrected in the tests.

## Other suites
- `test_core.py` — step result serialization, state machine legality, dependency
  graph, config defaults, event bus.
- `test_security.py` — delete and overwrite require confirmation; new files do not;
  protected folder guard; injection-phrase detection.
- `test_models_memory_skills.py` — GGUF discovery and name profiling, discovery does
  not load weights, offline routing, inference with network blocked, memory
  persistence across connections, skill matching.
- `test_headless_ops.py` — real folder/file create-read-write, find, real subprocess
  exit codes, clipboard (or honest UNSUPPORTED), GUI ops reported UNSUPPORTED, path
  escape blocked.
- `test_desktop.py` — sources compile; widget modules exist; UI construction test
  (skipped without libGL).

## Measurements (this sandbox, measured)
- Folder goal through the full orchestrator (20 runs): 20/20 completed; latency
  median 0.9 ms, p95 1.2 ms.
- Process RSS after runtime build: 23.6 MB. Host RAM used during measurement: ~296 MB of 3939 MB.
- The offline heuristic runs ~1.7 M calls/s; this measures string code, not a language
  model, and is not evidence of model speed.
- Not measured (no model or Windows desktop available): model inference speed, CPU
  utilization during GUI automation, GUI execution latency, recovery success rate on
  real applications, action verification rate on real applications.

## Not verified
- Windows desktop control (WindowsBackend), real applications, UI Automation.
- Local LLM / VLM inference (no model is bundled; GGUF/ONNX backends untested with a real file).
- OCR (tesseract not installed).
- EXE and installer builds (PyInstaller / Inno Setup run on Windows only).
- Not implemented yet: a visible on-screen activity indicator and a global STOP hotkey.
  The STOP button in the desktop UI calls orchestrator.cancel(), which is covered by test J.
