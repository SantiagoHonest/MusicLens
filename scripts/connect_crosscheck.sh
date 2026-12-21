#!/usr/bin/env bash
# Start a throwaway MusicLens (own data folder, port 8799), run SynthMate's real client against it, stop it.
set -euo pipefail
cd "$(dirname "$0")/.."
SYNTHMATE="${SYNTHMATE:-../SynthMate}"
export MUSICLENS_DATA_DIR="$(mktemp -d)" MUSICLENS_PORT=8799
.venv/bin/python -m musiclens_api.main > "$MUSICLENS_DATA_DIR/server.log" 2>&1 &
SERVER=$!
trap 'kill $SERVER 2>/dev/null; rm -rf "$MUSICLENS_DATA_DIR"' EXIT
for _ in $(seq 1 50); do curl -sf -o /dev/null http://127.0.0.1:8799/api/connect/v1/health && break; sleep 0.2; done
node --experimental-transform-types --no-warnings scripts/connect_crosscheck.mjs "$SYNTHMATE" http://127.0.0.1:8799
