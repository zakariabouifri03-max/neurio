"""Central configuration and filesystem layout for NEXORA AI."""

from __future__ import annotations

import os
from pathlib import Path

# Project root: nexora/
PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"

DATA_DIR = Path(os.getenv("NEXORA_DATA_DIR", str(PROJECT_ROOT / "data"))).expanduser().resolve()
DB_PATH = DATA_DIR / "nexora.db"
MODELS_DIR = DATA_DIR / "models"
WORKSPACE_DIR = DATA_DIR / "workspace"
UPLOADS_DIR = DATA_DIR / "uploads"
EVAL_DIR = DATA_DIR / "evaluations"

for _directory in (DATA_DIR, MODELS_DIR, WORKSPACE_DIR, UPLOADS_DIR, EVAL_DIR):
    _directory.mkdir(parents=True, exist_ok=True)

# Server
HOST = os.getenv("NEXORA_HOST", "0.0.0.0")
PORT = int(os.getenv("NEXORA_PORT", "8787"))

# Inference defaults
DEFAULT_CTX = int(os.getenv("NEXORA_CTX", "2048"))
DEFAULT_MAX_TOKENS = int(os.getenv("NEXORA_MAX_TOKENS", "512"))
DEFAULT_TEMPERATURE = float(os.getenv("NEXORA_TEMPERATURE", "0.7"))
INFERENCE_THREADS = int(os.getenv("NEXORA_THREADS", "0"))  # 0 = auto
UNLOAD_AFTER_SECONDS = int(os.getenv("NEXORA_UNLOAD_AFTER", "600"))

# Optional external/local endpoints (never required)
OLLAMA_BASE_URL = os.getenv("NEXORA_OLLAMA_URL", "http://127.0.0.1:11434")
OPENAI_COMPAT_BASE_URL = os.getenv("NEXORA_OPENAI_COMPAT_URL", "")
OPENAI_COMPAT_API_KEY = os.getenv("NEXORA_OPENAI_COMPAT_KEY", "")

# Sandbox limits
SANDBOX_COMMAND_TIMEOUT = int(os.getenv("NEXORA_CMD_TIMEOUT", "30"))
SANDBOX_MAX_OUTPUT = int(os.getenv("NEXORA_CMD_MAX_OUTPUT", "20000"))

# Context / memory
MAX_CONTEXT_MESSAGES = int(os.getenv("NEXORA_MAX_CONTEXT_MESSAGES", "24"))
MAX_CONTEXT_CHARS = int(os.getenv("NEXORA_MAX_CONTEXT_CHARS", "7000"))
