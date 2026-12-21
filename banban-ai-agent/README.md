# BanBan AI Agent

A real Windows desktop AI agent (Python 3.11 + PySide6): natural-language instructions →
structured plan → verified tool execution on your files, projects, browser and desktop.

> **Zero-config start:** with no API key at all, BanBan runs its built-in offline provider +
> rule-based planner. Creating files/folders/projects, remembering things, running confined
> terminal commands and dry-run computer control all work immediately. Add a cloud key or a
> local Ollama model in Settings for open-ended chat and screenshot vision.

## Quick start (Windows 11, 64-bit)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
python scripts\install.py          # deps + Playwright Chromium
python main.py                     # desktop app
python main.py --doctor            # environment check anytime
```

Headless / automation:

```powershell
python main.py --cli "Create a Python project called demo" --dry-run --yes
python main.py --screenshot shot.png
```

## What it actually does (all verified, nothing simulated in production mode)

| Area | Implementation |
|---|---|
| Task engine | State machine `IDLE→UNDERSTANDING→PLANNING→WAITING_FOR_PERMISSION→EXECUTING→OBSERVING→VERIFYING→COMPLETED` (+PAUSED/CANCELLED/FAILED/NEEDS_USER_INPUT), bounded steps/retries, per-step verification, audit log |
| Files | Create/read/edit/append/rename/organize/search — confined to workspace + Desktop/Documents/Downloads, overwrite/delete always ask first |
| Coding agent | Scaffolds runnable Python / website / React / Node / Android projects; runs tests in a confined terminal (argv-only, no shell, timeout, approval gate) |
| Browser | Playwright Chromium, DOM-first: open, read, search, click, fill, links, screenshot, download, tab management |
| Computer use | pyautogui mouse/keyboard (click, double/right, scroll, drag, type, hotkeys), screenshots (downscaled), window listing; Windows UI Automation (pywinauto) selectors preferred where available; Emergency Stop checked before every input |
| Memory | SQLite: preferences, project notes, task summaries, conversation history — searchable/editable/deletable in the UI; secrets are scrubbed before storage |
| AI providers | Offline built-in · OpenAI-compatible cloud (streaming + vision) · local Ollama. Keys live in **Windows Credential Manager** (via `keyring`), never in plaintext files |
| UI | Dark charcoal + purple PySide6 app: sidebar, conversation, live plan/log/screenshot, right status panel, bottom command bar, approval dialogs, pause/resume/stop |

## Example instructions

```
Create a Python project called invoicer and run its tests
Research the best free video editing software, compare the options, and save a report
Open https://example.com, read it and summarise it
Create a folder called "Invoices 2026"
Remember that my invoices folder is on the Desktop
Take a screenshot
Run the command "python --version"
Delete the file old-draft.txt          ← asks permission first
```

## Safety model

- Sensitive operations (delete, overwrite, launch apps, type, browser form-fill/upload,
  arbitrary terminal commands) require explicit approval in the UI dialog; headless CLI
  denies them unless `--yes` is passed.
- Terminal: workspace-confined cwd, no shell metacharacters, blocked commands (sudo, format…),
  output truncation, timeouts.
- Emergency Stop (Stop button / `⛔`) halts the engine between actions and blocks driver input.
- API keys: OS credential store only. If no keyring exists, BanBan keeps the key in memory
  for the session and tells you — it never writes plaintext keys.

## Building the Windows .exe

PyInstaller executables are per-platform, so build **on Windows**:

```powershell
python scripts\build.py                 # dist\BanBanAI\BanBanAI.exe (+ zip)
python scripts\build.py --onefile       # single-file dist\BanBanAI.exe
python scripts\build.py --installer     # also installer\Output\BanBanAI-Setup.exe (needs Inno Setup 6)
```

## Tests

```powershell
python -m pytest tests -q               # 60 tests: unit + integration + UI smoke (offscreen Qt)
```

## Project layout

```
banban-ai-agent/
├── main.py                  # GUI / CLI entry (--cli, --doctor, --screenshot)
├── BanBanAI.spec            # PyInstaller spec
├── requirements.txt  pyproject.toml
├── app/
│   ├── config.py            # settings + per-user data paths (%APPDATA%\BanBanAI)
│   ├── factory.py           # service wiring
│   ├── core/                # event bus, errors, logging
│   ├── security/            # credential store, permissions, emergency stop, scrubbing
│   ├── database/  memory/   # SQLite store + memory facade
│   ├── models/              # offline / OpenAI-compatible / Ollama providers
│   ├── planner/             # rule-based + LLM planner -> verifiable steps
│   ├── agent/               # tools registry + execution/verification engine
│   ├── computer/            # pyautogui driver (+dry-run), screenshots, windows, UIA
│   ├── browser/             # Playwright engine
│   ├── files/               # confined file operations
│   ├── coding/              # project templates + confined terminal
│   └── ui/                  # PySide6 interface (theme, worker bridge, main window)
├── assets/icons/            # app icon (.ico/.png)
├── installer/BanBanAI.iss   # Inno Setup script
├── scripts/                 # install.py / build.py
├── docs/                    # ARCHITECTURE.md, USER_GUIDE.md
└── tests/                   # unit/ integration/ automation/
```

Data lives under `%APPDATA%\BanBanAI\` (settings.json, banban.db, workspace/, screenshots/, logs/).
Set `BANBAN_DATA_DIR` / `BANBAN_WORKSPACE` to relocate (used by tests).

See [docs/USER_GUIDE.md](docs/USER_GUIDE.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
