# BanBan AI Agent — User Guide

## First launch (no key needed)
1. `python scripts\install.py` then `python main.py` (or run the installed `BanBanAI.exe`).
2. BanBan starts with the **Offline** provider: try
   `Create a Python project called demo`, `Remember that …`, or `hello`.
3. Your workspace is `%APPDATA%\BanBanAI\workspace` — everything BanBan creates goes there
   (Desktop/Documents/Downloads access is also enabled for file operations).

## Giving BanBan a brain (optional)
Settings → AI provider:
- **Cloud API (OpenAI-compatible):** paste your key (stored in Windows Credential Manager),
  set base URL/model (e.g. `https://api.openai.com/v1`, `gpt-4o-mini`; vision model
  `gpt-4o-mini`/`gpt-4o` also works for screenshots). Click **Test connection**.
  Works with OpenAI, OpenRouter, Groq, Together, LM Studio and other compatible endpoints.
- **Local model (Ollama):** install [Ollama](https://ollama.com), `ollama pull llama3.1:8b`
  (or `llava` for vision), leave URL `http://127.0.0.1:11434`, Test connection.
- **Offline:** no key, no internet; rule-based task execution only.

## Permissions & safety
- Deleting, overwriting, launching apps, typing, form-filling, uploads and terminal
  commands pop an **approval dialog**. Deny = the step fails honestly and BanBan explains.
- Disable this only if you understand the trade-off (Settings → uncheck "Ask before…").
- **⛔ Stop** (bottom bar / Computer Use page) halts everything immediately.
- Computer input can be switched to **dry-run** (Settings) to watch the plan without
  touching your real desktop — recommended for the first experiments.

## Pages
- **New Task / AI Chat:** type instructions; watch the plan, live log and step checklist.
- **Computer Use:** live screenshot, window list, emergency stop.
- **Browser:** open-and-summarise a URL; research-and-save-a-report.
- **Coding Agent:** scaffold python/website/react/nodejs/android projects; run Python tests.
- **Projects:** everything in your workspace (double-click to list its files).
- **Task History:** past tasks + long-term memory (delete entries you no longer want kept).
- **Settings:** provider, keys, safety toggles, step/retry limits, screenshot size.

## CLI
```
python main.py --doctor                                   # what's installed / missing
python main.py --cli "Create a folder called Reports"     # one-shot task
python main.py --cli "Delete the file x.txt" --yes        # auto-approve sensitive ops (careful!)
python main.py --cli "Take a screenshot" --dry-run        # simulated input
python main.py --screenshot C:\shot.png                   # screenshot to file
```

## Troubleshooting
| Symptom | Fix |
|---|---|
| "pyautogui is not installed" | `pip install pyautogui` (dry-run is used until then) |
| Browser steps fail to launch Chromium | `python -m playwright install chromium` |
| "No API key configured" | Settings → paste key → **Save key**, then Test connection |
| Ollama unreachable | Start Ollama; `ollama pull <model>`; check URL in Settings |
| Step says "could not be verified" | BanBan is telling the truth — read the reason, fix the prerequisite, re-ask |
| My file landed in the workspace, not Desktop | Bare filenames are created in the workspace. Give a full path under Desktop/Documents/Downloads (allowed roots), e.g. `C:\Users\you\Desktop\report.md`, or move it afterwards with "rename … to …" |
