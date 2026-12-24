# NEXORA SKY — Repository Audit (Phase 1 deliverable)

**Audit date:** 2026-12-24
**Auditor:** NEXORA SKY engineering agent
**Branch:** `arena/bd68c0c8-neurio` (base commit `04e969297c6964c1540cedf2bff6ce65a49142b0`)
**Environment found:** Linux x86_64, Python 3.11.2, 2 vCPUs, 3.8 GB RAM

---

## 1. Existing project architecture (ACTUAL)

The repository at the base commit is **NOT** the "NEXORA AI ecosystem"
described in the engineering prompt. It is a self-contained browser game:

- `index.html` — PWA shell for a 3D kart-racing game ("Bash Baqi Racing").
- `src/*.js` — Three.js r170 game logic (race engine, menu, builders, audio,
  post-processing, save, util).
- `vendor/three.module.js` — vendored Three.js (no CDN).
- `tools/video/*` — Python scripts that synthesize a 60s trailer (audio.py,
  cartoon.py, serve.py).
- `manifest.webmanifest`, `sw.js`, `icons/` — PWA offline plumbing.
- `video/*` — generated trailer + poster assets.

There is **no backend, no AI models, no training code, no tokenizer, no
checkpoint loader, no inference engine** in this repository.

## 2. Existing model inventory

| Prompt claims | Actually present |
|---|---|
| NEXORA-1, NEXORA Fast, NEXORA Think, NEXORA Code, NEXORA Search, NEXORA Ultra Chat | **None** |
| Custom tokenizer | **None** |
| Local training engine | **None** |
| Checkpoint loader | **None** |
| Existing memory/inference components | **None** |

**Conclusion:** There are no pre-existing NEXORA models to integrate. Per the
prompt's own rule *"Do not invent model capabilities"*, NEXORA SKY ships with a
**model-discovery + capability-registry** layer that detects models the *user*
has locally (GGUF via `llama-cpp-python`, ONNX via `onnxruntime`, etc.) and an
**offline heuristic fallback** so the product works with zero external APIs and
with no model downloaded.

## 3. Existing functional components (reusable)

The racing game is unrelated to an OS agent and is left intact. NEXORA SKY is
added as a parallel subtree (`nexora_sky/`) and does not modify the game.

## 4. Missing components (everything in the spec)

- Windows computer-control engine (UI Automation / pywinauto / PyAutoGUI).
- Screen perception (accessibility tree, OCR, vision).
- Multi-agent orchestrator (Core, Planner, Vision, Computer, Browser, Coder,
  Reasoner, Memory, Verifier, Security).
- Local model manager + capability registry + routing.
- Long-term memory + skill system.
- Closed-loop execution engine (state machine, execution graph, recovery).
- Desktop UI (PySide6).
- Security / permissions layer.
- Resource monitoring.
- Packaging (PyInstaller + Inno Setup).

## 5. Compatibility analysis

- The prompt targets **Windows 11 / Intel iGPU / 16 GB**. This build machine is
  **Linux**. Therefore the Windows-only backends (`windows_backend.py`,
  `accessibility.py`) are written as **real, guarded code** that imports and
  runs on Windows but degrades gracefully on Linux. All cross-platform logic is
  exercised by `pytest` on Linux.
- Local inference (GGUF/ONNX) is implemented but **not benchmarked here** because
  no model weights are present and the sandbox has 3.8 GB RAM. The manager
  reports capability honestly and will NOT auto-load enormous models.

## 6. Windows automation technology decisions

| Concern | Choice | Rationale |
|---|---|---|
| Mouse/keyboard | `pywinauto` + `PyAutoGUI` | Mature, accessible, cross-App. |
| UI introspection | Microsoft UI Automation via `comtypes`/`pywinauto` | Authoritative control + tree. |
| Screenshot | `mss` (fast) + `Pillow` | Cross-platform capture. |
| OCR | `pytesseract` / `easyocr` (optional) | Local OCR; disabled if binary absent. |
| Window mgmt | `pywinauto` + `win32gui` | Enumeration, focus, activation. |
| Clipboard | `pyperclip` | Cross-platform. |

All of the above are **optional dependencies**; import failures set a
capability flag rather than crashing the app.

## 7. Local inference strategy

- `ModelManager` discovers models in `models/` and user-specified paths.
- Backends: `gguf` (`llama-cpp-python`), `onnx` (`onnxruntime`), `offline`
  (pure-Python heuristic planner/reasoner that needs no weights).
- Routing: fast tasks → offline/heuristic; complex → best discovered LLM;
  coding → coding-tagged model; vision → vision-tagged model.
- Memory monitor prevents loading models that exceed available RAM.
- **No external AI API is ever contacted.** Network is blocked at the app layer
  for inference.

## 8. File modification plan

- Leave the racing game untouched.
- Create `nexora_sky/` subtree (the product).
- Create `scripts/run.py` launcher and `nexora_sky/cli.py`.
- Create packaging under `nexora_sky/packaging/`.
- Add `requirements*.txt`, `pyproject.toml`, `README.md`, `CHANGELOG.md`,
  `ARCHITECTURE.md`, `DEVELOPMENT_PLAN.md`, `TEST_REPORT.md`.

## 9. Hardware performance assessment

- Build sandbox: 2 vCPU / 3.8 GB — insufficient for large local LLMs; the
  offline fallback and small GGUF models are the only viable options here.
- Target machine: 16 GB / Intel iGPU — can host 3–8 B Q4 GGUF models with
  CPU+OpenVINO/llama.cpp. The manager is hardware-aware via `psutil`.

## 10. Phase-by-phase implementation schedule

See `DEVELOPMENT_PLAN.md`. Phases 1–7, 9–11 are implemented in this delivery;
Phase 12 (EXE) is delivered as **build scripts + Inno Setup script** that are
run on a Windows machine (cannot be executed in this Linux sandbox).
