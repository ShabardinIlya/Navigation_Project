#!/usr/bin/env bash
# Build and start the containers in the background.
# Pass --profile tls to add Caddy: scripts/deploy.sh --profile tls
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker is required." >&2
  exit 1
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example — review it before exposing the service."
fi

docker compose "$@" up -d --build
docker compose "$@" ps
