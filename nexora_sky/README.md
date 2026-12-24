# NEXORA SKY

A local autonomous Windows computer agent. Type a goal in natural language; NEXORA SKY
plans it, operates the computer through real control APIs, verifies every step
against evidence, and recovers from failures. **No external AI APIs** — all reasoning
runs on local models (or the built-in offline fallback).

> **Status (honest):** the engine, agents, orchestration, memory, skills, model
> manager, desktop UI code and packaging scripts are implemented. The verified test
> run was executed on **Linux** (this development sandbox). Real Windows application
> control (Notepad, Chrome, VS Code, UI Automation) is implemented but **not yet
> verified** on a Windows desktop. See `TEST_REPORT.md`.

## Quick start (development)

```bash
pip install -e ".[dev]"            # core + pytest
python -m nexora_sky.cli run "create a folder called Demo in Documents"
python -m nexora_sky.cli models    # list discovered local models
python -m nexora_sky.cli skills
python -m nexora_sky.cli gui       # desktop app (needs PySide6: pip install -e ".[ui]")
python -m pytest nexora_sky/tests  # run the test suite
```

On Windows add the `windows` extra (`pywinauto`, `pyautogui`, `pywin32`) for real
desktop control.

## Where things live

| Path | Purpose |
|---|---|
| `nexora_sky/agents/` | The 10 agents (Core, Planner, Vision, Computer, Browser, Coder, Reasoner, Memory, Verifier, Security) |
| `nexora_sky/orchestrator/` | Task state machine, execution graph, closed-loop run/verify/recover |
| `nexora_sky/automation/` | Unified computer-control API; headless and Windows backends |
| `nexora_sky/perception/` | Screenshots, OCR, accessibility tree |
| `nexora_sky/models/` | Local model discovery, capability registry, routing, backends |
| `nexora_sky/memory/` | Persistent SQLite memory (workflows, preferences, errors, history) |
| `nexora_sky/skills/` | Modular, versioned skill definitions |
| `nexora_sky/permissions/` | Confirmation gates, protected folders, injection scan |
| `nexora_sky/desktop/` | PySide6 dark desktop UI |
| `nexora_sky/monitoring/` | CPU / RAM sampling |
| `nexora_sky/packaging/` | PyInstaller spec and Inno Setup installer script |
| `nexora_sky/scripts/` | Windows build script |

Runtime data (config, memory DB, logs, sandbox) lives in the profile directory:
`%LOCALAPPDATA%\NexoraSky` on Windows, `~/.nexora_sky` elsewhere. Model files are
**not** bundled; place `.gguf` / `.onnx` files in the `models` folder under the profile
(or add paths under `extra_model_paths` in `config.yaml`).

## Safety

- Writes to operating-system folders (`/etc`, `/usr`, `C:\Windows`, `Program Files`, …) are hard-denied.
- Destructive operations (delete, overwrite an existing file, run a command) require
  confirmation unless auto-approval is explicitly enabled (testing only).
- Writes into protected folders (Documents, Pictures, Desktop, AppData on Windows) require confirmation.
- Web/file content is treated as untrusted; injection-style phrases are flagged.
- Recovery is bounded (`max_retries`); failures are reported as failures, never as success.

## Documentation

`CHANGELOG.md` · `ARCHITECTURE.md` · `DEVELOPMENT_PLAN.md` · `TEST_REPORT.md` · `AUDIT.md`
