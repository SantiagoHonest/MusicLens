#!/bin/bash
# Create ~/Applications/MusicLens.app, a launcher you can drag to the Dock. It runs this repository's launcher, so it
# always uses the branch checked out here. Run it again if you move the repository.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="${1:-$HOME/Applications}/MusicLens.app"
ICONSET="$(mktemp -d)/MusicLens.iconset"

mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" "$ICONSET"
chmod +x "$ROOT/scripts/launcher.sh"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>MusicLens</string>
  <key>CFBundleIdentifier</key><string>local.musiclens.launcher</string>
  <key>CFBundleExecutable</key><string>MusicLens</string>
  <key>CFBundleIconFile</key><string>MusicLens</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSUIElement</key><true/>
</dict></plist>
PLIST

# The launcher runs detached and this executable ends at once. If the long-running launcher were the app process,
# macOS could not deliver «open again» events to a bash script and would report that MusicLens "is not responding".
# A second opening starts a short launcher that finds the services healthy, shows the window and exits.
cat > "$APP/Contents/MacOS/MusicLens" <<SCRIPT
#!/bin/bash
nohup "$ROOT/scripts/launcher.sh" >/dev/null 2>&1 &
SCRIPT
chmod +x "$APP/Contents/MacOS/MusicLens"

# Icon: the favicon mark drawn once at 1024 px, then scaled to every size macOS needs.
MASTER="$ICONSET/master.png"
"$ROOT/.venv/bin/python" "$ROOT/scripts/make_icon.py" "$MASTER"
for size in 16 32 128 256 512; do
  sips -z "$size" "$size" "$MASTER" --out "$ICONSET/icon_${size}x${size}.png" >/dev/null
  sips -z "$((size * 2))" "$((size * 2))" "$MASTER" --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null
done
rm "$MASTER"
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/MusicLens.icns"

echo "Creada: $APP"
echo "Ábrela una vez (clic derecho → Abrir) y arrástrala al Dock."
