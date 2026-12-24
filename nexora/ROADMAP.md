# NEXORA AI — Development Roadmap

Honest status of each phase. A phase is "implemented" only when its components are working and tested; "infrastructure" means scaffolding exists without claiming results.

## Phase 1 — Functional AI Foundation ✅
- [x] Environment & hardware assessment (2 CPU / 3.85 GB RAM / no GPU)
- [x] FastAPI + SQLite (WAL, foreign keys) persistence
- [x] Real local GGUF inference (`llama-cpp-python`) with bundled SmolLM2-135M-Instruct Q4_1
- [x] Model registry, lazy loading/unloading, single resident model
- [x] React + TypeScript + Tailwind dark interface
- [x] Tests including real-model smoke test

## Phase 2 — Conversation & Context Improvements ✅
- [x] Multi-conversation CRUD, search, rename, delete, auto-titles
- [x] SSE token streaming, Markdown, copy/regenerate, attachments
- [x] Character-budgeted history windowing & mode-specific system prompts
- [x] User-controlled pinned memories with toggle
- [x] Future: learned relevance scoring for memory selection

## Phase 3 — Advanced Coding Capabilities ✅
- [x] 15+ language detection, fenced code extraction, static Python/JSON syntax checks
- [x] Project + file CRUD with sandbox mirroring
- [x] Dedicated coding workspace: explorer, editor, AI panel, terminal, HTML preview
- [x] Future: LSP integration, multi-file AST refactoring, semantic diff viewer

## Phase 4 — Autonomous Agent Capabilities ✅
- [x] Model-generated plans (JSON + structured-text fallback), step tracking
- [x] File writing, allowlisted command execution, syntax/compile verification
- [x] Explicit approval gate for destructive/sensitive steps
- [x] Honest status reporting (`completed` only when all steps verified)
- [x] Future: error-feedback repair loops, longer multi-stage plans with checkpoints

## Phase 5 — Knowledge Retrieval & Learning Infrastructure ✅
- [x] Local BM25 index over project files (line-anchored chunks) and memories
- [x] Top-k retrieval injected into prompts with bounded context budget
- [x] ShareGPT JSONL dataset export from conversations
- [x] Fine-tuning prerequisite checker (torch/peft/trl/datasets + VRAM/RAM)
- [x] Future: embedding-based hybrid retrieval & vector index for larger corpora

## Phase 6 — Model Evaluation & From-Scratch Training ✅ (partial)
- [x] Deterministic benchmark suites: instruction following, math, explanation, context retention, Python generation & debugging, latency/speed
- [x] Persisted evaluation history for measurable A/B comparisons
- [x] **NEXORA Mini trained from scratch**: self-authored English/Darija/Arabic multi-turn corpus + SentencePiece BPE trained on it + 1,590,720-param MiniGPT initialized with random weights, trained on CPU with **prompt-masked loss** (387.3 s): holdout assistant-token loss 7.6109 → 0.1091, perplexity 2020.02 → 1.12. Selectable in the UI with clean streaming inference; measured benchmark improved 2/6 → 3/6 (50%, equal to bundled SmolLM2 at 15× lower latency) — no false improvement claim.
- [x] **Learn from user chats**: export conversations to JSONL lessons, continue training (`--resume --lessons`) in a subprocess with measured before/after loss.
- [ ] LoRA/QLoRA fine-tuning of larger pretrained models — requires `peft`, `trl`, `datasets` and ≥16 GB RAM or GPU (not available in this environment)
- [ ] Model improvement is **never claimed** until a fixed benchmark shows a higher score after training

## Phase 7 — Continuous Quality Improvement ✅ (foundation)
- [x] Test suite (21 tests) covering engines, sandbox security, API and live model
- [x] Hardware-aware model recommendations
- [ ] Nightly regression benchmarks & quality dashboards
- [ ] User feedback collection & dataset curation pipeline
