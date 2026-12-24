# Changelog

## 0.1.0 — unreleased (development)

### Added
- Repository audit (`AUDIT.md`): the repository is a Three.js game; no NEXORA model
  weights or checkpoints exist in it. NEXORA SKY is built as a parallel package.
- Core: shared types, structured `OperationResult` / `StepResult`, config (YAML,
  profile-aware), event bus, logging, runtime assembly (`build_runtime`).
- Orchestrator: task state machine (PENDING→PLANNING→RUNNING↔PAUSED→RECOVERING→
  COMPLETED/FAILED/CANCELLED), dependency-aware execution graph, per-step security
  gate, timeouts, post-condition verification, bounded reasoner-driven recovery,
  pause/resume/cancel.
- Agents: all ten (Core, Planner, Vision, Computer, Browser, Coder, Reasoner, Memory,
  Verifier, Security) with a common registry.
- Automation: headless backend (real file, process, clipboard, screenshot ops; GUI ops
  honestly report UNSUPPORTED) and Windows backend (pywinauto / pyautogui / win32gui /
  mss, lazy-imported).
- Perception: screenshot capture, OCR (pytesseract / easyocr, optional), Windows
  accessibility-tree walker.
- Models: discovery of local GGUF/ONNX files, capability profiling from file names,
  RAM-budget check, role routing with offline fallback, GGUF/ONNX backends (optional deps).
- Memory: SQLite store for workflows, preferences, errors, task history.
- Skills: 11 built-in skill definitions; loadable JSON skills from the profile.
- Monitoring: CPU/RAM sampling published on the event bus.
- Desktop: PySide6 dark UI (sidebar, chat/command, plan, observer panel, run controls).
- CLI: `nexora-sky run | models | memory | skills | gui`.
- Packaging scripts: PyInstaller spec, Inno Setup installer, Windows build script.
- Test suite (34 passing on Linux; see `TEST_REPORT.md`).

### Fixed during verification
- Orchestrator: `StepResult` lacked `to_dict()`, so every step crashed.
- Orchestrator: step timeout waited for hung workers (`with` block) — now non-blocking.
- Orchestrator: a fresh task could not start (PENDING→RUNNING illegal) — now goes through PLANNING.
- Orchestrator: recovery steps depended on the failed step, so recovery never ran;
  recovery was also unbounded — now the failed step waits on its recovery steps and
  recoveries are capped by `max_retries`.
- Reasoner: read a non-existent `StepResult.error`, silently disabling recovery; its
  "missing file" recovery fabricated an empty file — now it searches for the file.
- Security: overwriting an existing file and writes into protected folders did not
  require confirmation — now they do.
- Config: the profile directory passed by the caller was ignored; Windows protected
  folder list was assigned to the class, not the instance.
- Headless backend: GUI "unsupported" handlers crashed instead of reporting UNSUPPORTED.
- Package imports: wrong relative import in the orchestrator, invalid re-exports in
  `models` and `automation`.
