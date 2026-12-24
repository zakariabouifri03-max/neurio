#!/usr/bin/env bash
# NEXORA AI — one-command local launch (backend + built frontend on a single port)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [ ! -x "$ROOT/.venv/bin/python" ]; then
  echo "[NEXORA] Creating Python virtual environment..."
  python3 -m venv "$ROOT/.venv"
  "$ROOT/.venv/bin/pip" install -r "$ROOT/requirements.txt"
fi

if [ ! -f "$ROOT/frontend/dist/index.html" ]; then
  echo "[NEXORA] Building frontend..."
  (cd "$ROOT/frontend" && npm install && npm run build)
fi

echo "[NEXORA] Starting NEXORA AI on http://0.0.0.0:${NEXORA_PORT:-8787}"
exec "$ROOT/.venv/bin/python" -m uvicorn app.main:app \
  --app-dir "$ROOT/backend" \
  --host "${NEXORA_HOST:-0.0.0.0}" \
  --port "${NEXORA_PORT:-8787}"
