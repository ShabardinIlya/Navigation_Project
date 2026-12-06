#!/usr/bin/env bash
# Stop the PDR server container and the Serveo tunnel started by start.sh.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONTAINER="${PDR_CONTAINER:-pdr}"
STATE="${XDG_STATE_HOME:-$HOME/.local/state}/pdr"

# Tunnel(s)
mapfile -t tunnels < <(pgrep -f '[s]sh .*serveo\.net' || true)
for pid in "${tunnels[@]}"; do
  kill "$pid" 2>/dev/null || true
done
if [ "${#tunnels[@]}" -gt 0 ]; then
  echo "Туннель остановлен (${#tunnels[@]} процесс(ов))."
else
  echo "Активного туннеля нет."
fi

# Server container
if docker inspect "$CONTAINER" >/dev/null 2>&1; then
  docker update --restart=no "$CONTAINER" >/dev/null 2>&1 || true
  docker stop "$CONTAINER" >/dev/null 2>&1 || true
  echo "Сервер остановлен (контейнер $CONTAINER)."
else
  echo "Контейнера $CONTAINER нет."
fi

rm -f "$STATE/url.txt" "$STATE/tunnel.pid"
echo "Готово. Ничего не запущено автоматически; для старта: $ROOT/scripts/start.sh"
