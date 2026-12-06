#!/usr/bin/env bash
# One-command launcher: PDR server (Docker) + public HTTPS tunnel (Serveo).
#
# Nothing is installed as a service and nothing starts on boot. Run this
# script when you need the app; it prints the public URL. Stop with
# scripts/stop.sh.
#
# The server container runs with --restart no on purpose. The host source
# tree is mounted read-only into the image (which already has the Python
# dependencies), so edits to server/*.py and client/dist are picked up
# without rebuilding the image. Rebuild the image only when dependencies
# in server/pyproject.toml change.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${PORT:-8000}"
CONTAINER="${PDR_CONTAINER:-pdr}"
IMAGE="${PDR_IMAGE:-pdr-web:test}"
SUBDOMAIN="${SUBDOMAIN:-}"

STATE="${XDG_STATE_HOME:-$HOME/.local/state}/pdr"
TUNNEL_LOG="$STATE/tunnel.log"
URL_FILE="$STATE/url.txt"
mkdir -p "$STATE"

info() { printf '%s\n' "$*"; }
fail() { printf 'Ошибка: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || fail "не найден docker"
command -v ssh >/dev/null 2>&1 || fail "не найден ssh"
command -v curl >/dev/null 2>&1 || fail "не найден curl"

docker info >/dev/null 2>&1 || fail "Docker не запущен. Запустите: sudo systemctl start docker"

docker image inspect "$IMAGE" >/dev/null 2>&1 || fail \
  "образ $IMAGE не найден. Соберите его: docker build -t $IMAGE '$ROOT'"

# ---------------------------------------------------------------- server ----
restart_policy="$(docker inspect -f '{{.HostConfig.RestartPolicy.Name}}' "$CONTAINER" 2>/dev/null || true)"
running="$(docker inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null || true)"
label="$(docker inspect -f '{{index .Config.Labels "pdr.launcher"}}' "$CONTAINER" 2>/dev/null || true)"
healthy=0
if [ "$running" = "true" ] && [ "$label" = "1" ] \
   && curl -fsS -m 3 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
  healthy=1
fi

if [ "$healthy" = "1" ]; then
  # Never let a leftover container auto-start after a reboot.
  if [ "$restart_policy" != "no" ]; then
    docker update --restart=no "$CONTAINER" >/dev/null
  fi
  info "Сервер уже работает: контейнер $CONTAINER, порт $PORT"
else
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true

  mounts=(-v "$ROOT/server:/app/server:ro")
  if [ -f "$ROOT/client/dist/index.html" ]; then
    mounts+=(-v "$ROOT/client/dist:/app/client/dist:ro")
  else
    info "Внимание: $ROOT/client/dist отсутствует — используется клиент из образа."
  fi

  docker run -d --name "$CONTAINER" --restart no \
    --label pdr.launcher=1 \
    -e PORT="$PORT" \
    -p "$PORT:$PORT" \
    "${mounts[@]}" \
    "$IMAGE" >/dev/null
  info "Сервер запущен: контейнер $CONTAINER, порт $PORT"
fi

# --------------------------------------------------------------- health ----
for _ in $(seq 1 40); do
  if curl -fsS -m 2 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done
if ! curl -fsS -m 3 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
  docker logs --tail 30 "$CONTAINER" >&2 || true
  fail "сервер не отвечает на http://127.0.0.1:$PORT/health"
fi

# --------------------------------------------------------------- tunnel ----
# Close previous Serveo tunnels so only one is active and the URL is fresh.
mapfile -t old_tunnels < <(pgrep -f '[s]sh .*serveo\.net' || true)
for pid in "${old_tunnels[@]}"; do
  kill "$pid" 2>/dev/null || true
done
sleep 1

: > "$TUNNEL_LOG"
remote_forward="${SUBDOMAIN:+$SUBDOMAIN:}80:localhost:$PORT"
nohup ssh -o StrictHostKeyChecking=accept-new \
  -o ServerAliveInterval=30 \
  -o ExitOnForwardFailure=yes \
  -o ConnectTimeout=15 \
  -R "$remote_forward" serveo.net \
  >"$TUNNEL_LOG" 2>&1 &
tunnel_pid=$!
printf '%s\n' "$tunnel_pid" > "$STATE/tunnel.pid"
info "Туннель запущен (ssh pid $tunnel_pid)…"

url=""
for _ in $(seq 1 60); do
  url="$(grep -oE 'https://[A-Za-z0-9.-]+\.(serveousercontent\.com|serveo\.net)' "$TUNNEL_LOG" | head -1 || true)"
  [ -n "$url" ] && break
  if grep -qiE 'expired|permission denied|connection refused|could not resolve' "$TUNNEL_LOG"; then
    break
  fi
  sleep 0.5
done

if [ -z "$url" ]; then
  tail -30 "$TUNNEL_LOG" >&2 || true
  fail "не удалось получить публичную ссылку. Лог: $TUNNEL_LOG"
fi

printf '%s\n' "$url" > "$URL_FILE"

echo
info "Ссылка создана:"
info ""
info "  $url"
info ""
info "Проверяю доступность через туннель (Serveo иногда включается до 1–2 минут)…"

# Serveo may take a minute or two before the hostname starts forwarding.
tunnel_ok=0
for attempt in $(seq 1 30); do
  if curl -4 -fsS -m 8 "$url/health" >/dev/null 2>&1; then
    tunnel_ok=1
    break
  fi
  if [ $((attempt % 10)) -eq 0 ]; then
    info "  … ещё ждём ($((attempt * 3)) с)"
  fi
  sleep 3
done

echo
if [ "$tunnel_ok" = "1" ]; then
  info "Туннель работает, можно открывать ссылку."
else
  info "Serveo ещё не начал проксировать. Ссылка уже создана — откройте её"
  info "через 1–2 минуты. Если не откроется, перезапустите скрипт."
fi
info ""
info "Локально:     http://localhost:$PORT"
info "Лог туннеля:  $TUNNEL_LOG"
info "Ссылка сохранена: $URL_FILE"
info "Остановить:   $ROOT/scripts/stop.sh"
info ""
info "Если браузер покажет предупреждение Serveo — нажмите «Continue to Site»."
