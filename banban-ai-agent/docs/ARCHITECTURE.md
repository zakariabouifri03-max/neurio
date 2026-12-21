# BanBan AI Agent — Architecture

## Principles
1. **Verified execution over claimed success.** Every tool returns a `verified` verdict
   computed from real state (file exists + size matches, process alive, HTTP status,
   cursor position, exit code…). The engine treats "no verdict" as failure.
2. **Qt-free core.** The agent engine, planner, tools, providers, DB and drivers never
   import PySide6. The UI subscribes to an event bus and runs the engine on a thread.
   This is what makes the whole brain unit-testable headless.
3. **Bounded autonomy.** Plans are capped (`max_steps_per_task`), retries capped
   (`step_retries`), browser/terminal calls time out. On unrecoverable failure the
   engine stops in `NEEDS_USER_INPUT` with an honest explanation instead of looping.
4. **Least privilege.** File roots confined, terminal argv-only + cwd-confined,
   sensitive tools gated by `PermissionManager`, secrets in the OS credential store.

## Request -> completion flow
```
UI/CLI instruction
  -> AgentEngine.run()
     UNDERSTANDING  log + persist task
     PLANNING       make_plan(): LLM plan (validated against tool registry) or rule plan
     for each Step:
        EXECUTING   (WAITING_FOR_PERMISSION first if sensitive -> approval dialog)
        tool(ctx, args with {sN.key} templates resolved from prior outputs)
        OBSERVING/VERIFYING  check result.verified; retry w/ recovery rules
     COMPLETED / NEEDS_USER_INPUT / CANCELLED -> final_text persisted + summarised to memory
```
Events (`plan.ready`, `step.started/completed/failed`, `approval.*`, `task.state`,
`screenshot`, `log`) drive the live UI: plan checklist, progress bar, tool list, screenshot pane.

## Recovery rules (bounded)
- Per-step retry up to `step_retries` with backoff.
- `browser.search` retry switches Bing → DuckDuckGo once (different bot defenses).
- Permission denial and non-recoverable `ToolError`s stop immediately for the user.
- EmergencyStop checked before every step and inside drivers before every input event;
  Pause/Resume via condition variable.

## Providers
`app/models` defines one interface (`chat`, `chat_stream`, `complete_json`,
`describe_image`, `test_connection`). Implementations:
- **OfflineProvider** — deterministic local answers + rule planner; zero dependencies.
- **OpenAICompatProvider** — any `/v1/chat/completions` endpoint; SSE streaming; vision
  via `image_url` parts; key from credential store (`openai-compatible` entry).
- **OllamaProvider** — local `/api/chat` + `/api/tags`; NDJSON streaming; vision via
  base64 `images` (llava-class models).

Planner prefers a validated LLM plan only for non-offline providers; any malformed or
unknown-tool plan falls back to rules. Vision: `computer.describe` tool screenshots and
calls `describe_image`; text-only models raise a clear `ProviderError`.

## Computer control
- Driver abstraction with two backends: `PyAutoGuiDriver` (real) and `DryRunDriver`
  (records, honest `verified=False` for effects). Selected by Settings/dry-run,
  auto-falls back with a warning when pyautogui/display is unavailable.
- Observation: screenshot backends pyautogui → mss → PIL.ImageGrab, downscaled to
  `screenshot_max_width`; windows via pywinauto UIA → win32gui → pyautogui → wmctrl.
- `windows_uia.find_and_click/list_elements` implement selector-first interaction on
  Windows ("prefer UI Automation over coordinates", per spec §3).

## Storage
Single SQLite DB (WAL): `memories`, `tasks`, `messages`, `audit`, `kv`.
All user text passes `scrub_secret()` before persistence. Credentials never enter the DB.
Settings JSON holds only non-secret config.

## Threading
UI thread ↔ one `AgentWorker` QThread running the engine. Approvals cross threads via
`ApprovalBridge`: worker blocks on an `Event`, main thread shows the dialog and answers.
Browser (Playwright sync API) lives entirely inside the worker/engine thread.
