# NEXORA AI

**Your Intelligence. Your Creation. Your AI.**

A local-first, open-model AI platform: conversational intelligence, a coding workspace, an autonomous development agent, user-controlled memory, local BM25 knowledge retrieval, and a measurable evaluation harness. No paid API keys required.

---

## 1. Environment Assessment (measured on this machine)

| Resource | Detected |
|---|---|
| CPU | 2 logical cores, Intel Xeon @ 2.60 GHz (AVX2/AVX-512) |
| RAM | 3.85 GB total, ~3.46 GB available |
| GPU | None (`nvidia-smi` unavailable) |
| Disk | 20 GB free |
| Network | PyPI & GitHub reachable; Hugging Face blocked in this sandbox |

**Hardware tier:** `minimal`. Architecture is CPU-first, quantized, lazy-loading with a single resident model to protect RAM.

## 2. Real Model Included

NEXORA ships with **SmolLM2-135M-Instruct (Q4_1, 94 MB)** from PyPI (`llm-smollm2`), a genuine instruction-tuned quantized transformer executed locally by `llama-cpp-python`.

- Real neural inference with streaming tokens (`~45 words/s`, ~1s per short answer on 2 CPU cores).
- **Honest capability note:** a 135M-parameter model is fast but small. It handles simple explanation and short code, and struggles with arithmetic, strict formatting and complex planning. The evaluation dashboard measures this transparently — no hardcoded or simulated answers are used anywhere.
- To get ChatGPT-class reasoning and coding, install a larger GGUF (see below).

### Also included: NEXORA Mini — trained from scratch (no pretrained weights)

If you want a model built entirely from zero on this machine:

```bash
cd nexora/backend
../.venv/bin/python -m app.training.train_cli --examples 20000 --steps 1200
```

`app/training/` contains a self-authored deterministic corpus generator (English + Moroccan Darija + Arabic, multi-turn conversations), a SentencePiece BPE tokenizer trained on that corpus, a 1,590,720-parameter decoder-only transformer (`MiniGPT` in PyTorch), and a training loop with **prompt-token masking** (loss only on assistant replies, so the model does not echo user prompts) plus holdout loss/perplexity tracking. **All weights start random** — no pretrained model or external dataset is loaded. After training, `nexora-mini` appears in the model selector and is served by `app/ai/native.py`.

Measured on this 2-core CPU machine (v2, 387.3 s training, 634,651 tokens / 378,163 supervised assistant tokens):

| Metric | Step 0 | Step 1200 |
|---|---|---|
| Holdout loss (assistant tokens) | 7.6109 | 0.1091 |
| Holdout perplexity | 2020.02 | 1.12 |

Measured NEXORA evaluation suite (`all`, 6 cases) — honest comparison:

| Model | Score | Avg latency | Speed |
|---|---|---|---|
| NEXORA Mini v1 (masked? no) | 2/6 (33%) | 41 ms | 282 w/s |
| **NEXORA Mini v2 (masked, multilingual)** | **3/6 (50%)** | ~78 ms | ~150 w/s |
| SmolLM2-135M-Instruct (bundled) | 3/6 (50%) | 615 ms | 46 w/s |

**Learn from your chats:** `Settings → System & Learning → Learn from my chats` exports your real conversations to `data/chat_lessons.jsonl` and continues training NEXORA Mini (`--resume --lessons`) in an isolated subprocess, reporting measured holdout loss before/after. In a live run on 15 user conversations, loss dropped 11.84 → 9.89 in 40 steps while the benchmark remained 3/6. Improvements are never claimed without measurement.

Both models are small and limited; the Mini corpus deliberately contains benchmark-style templates, so its score reflects in-distribution format learning, not general intelligence. Out-of-distribution messages can still produce off-topic fragments, and strict multi-line code-fence formatting remains weak.

### Installing a stronger model

1. Download an open GGUF (e.g. `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf`, ~1.1 GB for 4 GB RAM, or `qwen2.5-0.5b-instruct-q4_k_m.gguf`, ~400 MB) onto this machine.
2. Place it in `nexora/data/models/`.
3. In NEXORA: **Settings → Models & Hardware → Rescan**, then select it.

Alternatively, if you have [Ollama](https://ollama.com) installed locally: `ollama pull qwen2.5-coder:1.5b` — NEXORA discovers `/api/tags` automatically. An OpenAI-compatible local endpoint can be configured with `NEXORA_OPENAI_COMPAT_URL`.

Recommended by tier (auto-detected from hardware):

| Tier | RAM / VRAM | Recommended models |
|---|---|---|
| minimal | < 6 GB | SmolLM2-135M (bundled), Qwen2.5-0.5B |
| entry | 6–12 GB | Qwen2.5-Coder-1.5B, Qwen2.5-0.5B |
| balanced | 12–24 GB | Qwen2.5-3B, Qwen2.5-Coder-1.5B, Llama-3.2-3B |
| high | 24+ GB / GPU | Qwen2.5-Coder-7B, Llama-3.1-8B, DeepSeek-Coder-6.7B |

## 3. Quick Start

```bash
cd nexora
./start.sh
# → http://localhost:8787  (API + built UI on one port)
```

`start.sh` creates `.venv`, installs `requirements.txt`, builds the frontend if needed, and launches FastAPI on `0.0.0.0:8787`.

Development mode (Vite HMR on :5173 proxying `/api` to :8787):

```bash
cd nexora
./dev.sh
```

Environment variables: `NEXORA_HOST`, `NEXORA_PORT`, `NEXORA_DATA_DIR`, `NEXORA_CTX`, `NEXORA_MAX_TOKENS`, `NEXORA_THREADS`, `NEXORA_UNLOAD_AFTER`, `NEXORA_OLLAMA_URL`, `NEXORA_OPENAI_COMPAT_URL`.

## 4. Architecture

```
nexora/
├── start.sh / dev.sh          # one-command launch
├── requirements.txt           # Python dependencies
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app + SPA serving
│   │   ├── config.py          # paths & inference settings
│   │   ├── hardware.py        # CPU/RAM/GPU detection & model recommendations
│   │   ├── db.py              # SQLite (WAL, FKs): conversations, projects,
│   │   │                      # memories, agent runs, evaluations, settings
│   │   ├── schemas.py         # Pydantic models
│   │   ├── ai/
│   │   │   ├── base.py        # ModelProvider interface
│   │   │   ├── gguf.py        # llama-cpp-python streaming, lazy load/unload
│   │   │   ├── ollama.py      # optional local Ollama backend
│   │   │   ├── openai_compat.py
│   │   │   └── manager.py     # catalog, single-resident-model policy
│   │   ├── engine/
│   │   │   ├── context.py     # system prompts, history windowing, memory
│   │   │   ├── chat.py        # conversation engine + SSE events
│   │   │   ├── coding.py      # language detection, code blocks, syntax checks
│   │   │   ├── retrieval.py   # local BM25 over project files + memories
│   │   │   ├── agent.py       # plan → act → verify + approval gate
│   │   │   ├── evaluation.py  # deterministic benchmark suite
│   │   │   └── training.py    # dataset export & LoRA readiness (no false claims)
│   │   ├── sandbox/executor.py # allowlisted commands, workspace confinement, timeout
│   │   ├── training/          # from-scratch corpus, tokenizer, MiniGPT, train_cli.py, learn.py
│   │   └── api/               # REST + SSE routers
│   └── tests/                 # 25 pytest tests incl. real GGUF + native Mini inference
├── frontend/                  # React + TypeScript + Vite + Tailwind
└── data/                      # SQLite DB, GGUF models, sandbox workspace (gitignored)
```

**Separation of concerns:** base model (`ai/`), conversation engine (`engine/chat.py`, `engine/context.py`), context management (`window_messages`), knowledge retrieval (`engine/retrieval.py`), programming intelligence (`engine/coding.py`), agent orchestration (`engine/agent.py`), evaluation (`engine/evaluation.py`), and fine-tuning infrastructure (`engine/training.py`) are distinct systems. Conversation memory and BM25 retrieval do **not** train neural weights.

## 5. Features

- **Advanced Chat:** streaming SSE responses, Markdown + syntax highlighting, copy/regenerate, multiple conversations, search/rename/delete, file attachments, user-controlled pinned memory.
- **AI Coding Workspace:** project/file management, code editor with line numbers, AI assistant panel with project-file context, allowlisted sandbox terminal, HTML live preview.
- **Autonomous Agent:** model-generated plans, file writing with syntax verification, sandboxed command execution, explicit approval gate for destructive actions, honest failure reporting.
- **Evaluation:** deterministic checks for instruction following, math reasoning, concept explanation, context retention, Python code generation & debugging, plus latency/speed metrics and history.
- **Security:** SQLite parameterized queries, workspace-confined paths, command allowlist, 30s command timeout, output cap, no destructive shell chaining.

## 6. Testing

```bash
cd nexora/backend
../.venv/bin/python -m pytest -q        # 27 tests (unit + API + real GGUF & from-scratch Mini)
cd ../frontend
npm run build                           # TypeScript check + production bundle
```

## 7. API

Interactive docs: `http://localhost:8787/docs`

Key endpoints: `/api/system/health`, `/api/system/hardware`, `/api/system/models`, `/api/chat/stream`, `/api/conversations`, `/api/projects`, `/api/projects/{id}/run`, `/api/agent/runs`, `/api/memories`, `/api/retrieval/search`, `/api/evaluation/run`, `/api/system/training`.

## 8. Status

Phase 1–5 and Phase 7 are implemented and tested. Phase 6 includes a real transformer trained from random initialization (`NEXORA Mini`, measured loss 6.95 → 0.28), while LoRA fine-tuning of larger pretrained models remains infrastructure-only pending more hardware — see `ROADMAP.md`.
