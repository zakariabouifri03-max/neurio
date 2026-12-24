# NEXORA SKY — Architecture

## Principles
1. **Real control or honest failure.** Every operation returns an `OperationResult`
   with an `ActionStatus`: `REQUESTED` (issued) → `EXECUTED` (ran) → `VERIFIED`
   (effect confirmed), or `FAILED` / `UNSUPPORTED`. Nothing is reported as success
   without a verifier check.
2. **Local only.** No network calls to model or AI services. The model manager loads
   only local files.
3. **Closed loop.** Plan → security gate → execute (timeout) → verify → recover or fail.
4. **Bounded autonomy.** Destructive / protected / admin actions need confirmation.

## Runtime composition
`core/build_runtime.py` assembles a `RuntimeContext` (config, bus, logger, models,
memory, computer, perception, security, skills, monitor). It has no UI dependency, so
the engine is fully testable headlessly; the desktop app and CLI are thin wrappers.

## Execution loop (orchestrator/orchestrator.py)
```
goal → Planner (deterministic intent parser; optional LLM via ModelManager)
     → Task(steps with depends_on)
     → loop over ExecutionGraph.ready():
         SecurityPolicy.check_step      (blocks until confirmed)
         Agent.execute  (ThreadPool, step timeout, no blocking on hangs)
         Verifier.verify (post-conditions: path exists, return code 0, …)
         ok  → DONE
         fail → Reasoner.diagnose → recovery steps inserted;
                failed step WAITS on them; budget = config.max_retries per task
                no recovery / budget spent / attempts spent → FAILED
     → COMPLETED | FAILED | CANCELLED
```

## Agents (agents/)
Common `Agent` base with `name`, `capabilities`, `execute(step, ctx) -> StepResult`.
`AgentRegistry.select_for(step)` matches the agent name, then capability.
Core coordinates; Planner decomposes; Computer/Coder/Browser execute through the
computer-control API; Vision observes; Reasoner diagnoses; Verifier checks evidence;
Memory records; Security enforces policy.

## Computer control (automation/)
`ComputerControl.operate(ACTION, **args)` dispatches to the platform backend:
- `HeadlessBackend` (Linux/macOS, and the test environment): file, process, clipboard
  and screenshot operations. Relative paths resolve under the sandbox root; absolute paths
  are accepted (the user's own folders must be reachable). GUI operations return
  `UNSUPPORTED`. The backend does NOT confine paths: confinement is enforced by
  `SecurityPolicy`, which hard-denies writes to operating-system folders and requires
  confirmation for protected folders and overwrites.
- `WindowsBackend` (Windows): pywinauto UI Automation for element find/click/type,
  pyautogui for mouse/keyboard, win32gui for windows, mss for screenshots. Windows-only
  imports are lazy. **Not yet verified on a Windows desktop.**

## Perception (perception/)
Priority: accessibility tree → semantic UI Automation → OCR → screenshot → local VLM.
Implemented: screenshot (mss), OCR (optional pytesseract/easyocr), accessibility-tree
walker (Windows). Local VLM routing is handled by the model manager (see below) but no
vision model is bundled.

## Models (models/)
- `ModelManager.discover()` scans configured folders for `.gguf` / `.onnx` files and
  profiles them from the filename (parameter count, quantization, role hints).
- Memory check: estimated footprint must fit available RAM with 1 GB headroom.
- `select_for_role()` prefers smallest fitting quantized model; falls back to the
  built-in offline heuristic (`offline-heuristic`), which is **not** a neural model.
- Backends: `GGUFBackend` (llama-cpp-python), `ONNXBackend` (onnxruntime, CPU provider),
  `OfflineBackend`. Heavy backends are imported only when used.
- Capability profiles are derived from file metadata; they are not verified benchmarks.

## Memory (memory/) and skills (skills/)
SQLite (`data/memory.db`) stores workflows, preferences, error→solution pairs and task
history. Recall is keyword-ranked. Learning changes stored experience only — never model
weights. Skills are declarative (permissions, tools, instructions, validation, recovery,
version) and can be added as JSON files without touching core code.

## Security (permissions/)
`SecurityPolicy.check_step` classifies each step:
- destructive tools and overwrites of existing files → confirmation;
- mutations inside protected folders → confirmation;
- administrative / network / purchase / publish tools → confirmation.
`scan_for_injection` flags instruction-like phrases in external content.

## Desktop (desktop/)
PySide6 window: sidebar pages, command panel (Execute / Pause / Resume / STOP), plan
and observer panel (current step, timeline, latest screenshot, CPU/RAM). Background
work runs in a `QThread`; bus events reach the UI through Qt signals.

## Packaging (packaging/, scripts/)
PyInstaller spec → `NEXORA-SKY.exe` (windowed, no terminal). Inno Setup script →
`NEXORA-SKY-Setup.exe` with Start Menu and optional desktop shortcut. Uninstall keeps
user data. Model files are never bundled.
