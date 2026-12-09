#!/usr/bin/env bash
# Start the backend + dashboard from the project root.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/backend"
exec "$ROOT/.venv/bin/python" -m uvicorn app.main:app \
  --host "${BACKEND_HOST:-0.0.0.0}" --port "${BACKEND_PORT:-8099}"
