#!/bin/bash
# MusicLens launcher: starts the services, opens an app window in Chrome and stops everything when it closes.
# It also rebuilds the interface when its sources changed, and restarts on request (the "update" button writes a flag).
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

DATA="${MUSICLENS_DATA_DIR:-$HOME/Library/Application Support/MusicLens}"
PORT="${MUSICLENS_PORT:-8765}"
URL="http://127.0.0.1:$PORT"
LOG="$DATA/logs/launcher.log"
PROFILE="$DATA/chrome-profile" # Own Chrome profile: its processes tell us when the window is closed.
FLAG="$DATA/update.flag"
CHROME="/Applications/Google Chrome.app"
WEB="$ROOT/apps/web"
SERVICES_PID=""

mkdir -p "$DATA/logs"

log() { echo "$(date '+%F %T') $*" >> "$LOG"; }

notify() { osascript -e "display notification \"$1\" with title \"MusicLens\"" >/dev/null 2>&1 || true; }

is_healthy() { curl -sf -o /dev/null "$URL/api/connect/v1/health"; }

wait_until_healthy() {
  for _ in $(seq 1 120); do
    is_healthy && return 0
    [ -n "$SERVICES_PID" ] && ! kill -0 "$SERVICES_PID" 2>/dev/null && return 1
    sleep 0.5
  done
  return 1
}

# True when the built interface is missing or older than its sources.
needs_build() {
  local built="$WEB/dist/index.html"
  [ -f "$built" ] || return 0
  [ -n "$(find "$WEB/src" "$WEB/public" "$WEB/index.html" "$WEB/package.json" "$WEB/vite.config.ts" \
    -newer "$built" -print -quit 2>/dev/null)" ]
}

build_web_if_needed() {
  needs_build || return 0
  notify "Compilando la interfaz con los últimos cambios…"
  log "building interface"
  if ! npm run build --prefix "$WEB" >> "$LOG" 2>&1; then
    notify "No se pudo compilar la interfaz. Se usa la versión anterior (mira el registro)."
    log "build failed"
  fi
}

start_services() {
  MUSICLENS_LAUNCHER=1 "$ROOT/.venv/bin/python" "$ROOT/scripts/run.py" start >> "$LOG" 2>&1 &
  SERVICES_PID=$!
  log "services started (pid $SERVICES_PID)"
}

stop_services() {
  [ -n "$SERVICES_PID" ] || return 0
  kill -TERM "$SERVICES_PID" 2>/dev/null
  for _ in $(seq 1 30); do
    kill -0 "$SERVICES_PID" 2>/dev/null || break
    sleep 0.5
  done
  kill -KILL "$SERVICES_PID" 2>/dev/null
  SERVICES_PID=""
  log "services stopped"
}

open_window() {
  open -na "$CHROME" --args --user-data-dir="$PROFILE" --app="$URL" --no-first-run --no-default-browser-check
}

window_is_open() { pgrep -f "MusicLens/chrome-profile" >/dev/null; }

apply_update() {
  log "update requested"
  rm -f "$FLAG"
  stop_services
  build_web_if_needed
  start_services
  wait_until_healthy || { notify "MusicLens no pudo reiniciarse. Mira el registro."; return 1; }
}

if [ ! -d "$CHROME" ]; then
  notify "Instala Google Chrome para abrir MusicLens."
  exit 1
fi

# Already running (another launcher or «make start»): just bring the window up.
if is_healthy; then
  open_window
  exit 0
fi

if [ ! -x "$ROOT/.venv/bin/python" ]; then
  notify "Falta instalar MusicLens. Ejecuta «make setup» una vez."
  exit 1
fi

trap 'stop_services; exit 0' TERM INT HUP
trap stop_services EXIT

rm -f "$FLAG"
build_web_if_needed
start_services
if ! wait_until_healthy; then
  notify "MusicLens no pudo arrancar. Mira el registro en la carpeta de datos."
  exit 1
fi
open_window

# Wait for the window to appear, then keep watching until it is closed.
for _ in $(seq 1 40); do window_is_open && break; sleep 0.5; done
while window_is_open; do
  if [ -f "$FLAG" ]; then
    apply_update || exit 1
  elif ! kill -0 "$SERVICES_PID" 2>/dev/null; then
    notify "MusicLens se ha detenido. Mira el registro."
    exit 1
  fi
  sleep 1
done
log "window closed"
