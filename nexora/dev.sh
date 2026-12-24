#!/usr/bin/env bash
# NEXORA AI — development mode: FastAPI (:8787) + Vite HMR (:5173)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
"$ROOT/start.sh" &
BACKEND_PID=$!
trap 'kill $BACKEND_PID 2>/dev/null || true' EXIT
sleep 2
(cd "$ROOT/frontend" && npm run dev)
