#!/usr/bin/env bash
# Local development: build the client, install server deps if needed,
# then run uvicorn (via main.py) over plain HTTP.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT/client"
if ! command -v npm >/dev/null 2>&1; then
  echo "npm is required to build the client (Node.js 20+)." >&2
  exit 1
fi
npm install --no-audit --no-fund
npm run build

cd "$ROOT/server"
if ! python3 -c 'import fastapi, uvicorn, numpy, scipy, pymap3d' >/dev/null 2>&1; then
  echo "Installing server dependencies into the current Python environment..."
  python3 -m pip install -e '.[dev]'
fi

echo "Starting on http://${HOST:-0.0.0.0}:${PORT:-8000} (open localhost in a browser)"
exec python3 main.py
