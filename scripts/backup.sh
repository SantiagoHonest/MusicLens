#!/bin/sh
# Copy the library (without the model weights, which can be downloaded again).
set -eu
DATA="${MUSICLENS_DATA_DIR:-$HOME/Library/Application Support/MusicLens}"
TARGET="${1:-$HOME/Desktop/MusicLens-$(date +%Y%m%d-%H%M).tar.gz}"
SNAPSHOT="$(mktemp -d)"
trap 'rm -rf "$SNAPSHOT"' EXIT
# SQLite's own backup is consistent even while the app is open.
sqlite3 "$DATA/musiclens.sqlite3" ".backup '$SNAPSHOT/musiclens.sqlite3'"
cp -R "$DATA/projects" "$DATA/cache" "$SNAPSHOT/"
tar -czf "$TARGET" -C "$SNAPSHOT" .
echo "Copia guardada en $TARGET"
