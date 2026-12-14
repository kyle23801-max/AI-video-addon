#!/bin/bash
# Builds "Claude Live Cam.app" (a small launcher; no Xcode needed) into ~/Applications.
# It starts the local server, opens the UI in its own Chrome app window (separate profile, no tabs or address bar),
# and stops the server when that window is closed.
set -e
cd "$(dirname "$0")"; PROJ="$(pwd)"
PY=""; for c in /usr/local/bin/python3 /opt/homebrew/bin/python3 python3 /usr/bin/python3; do p=$(command -v "$c" 2>/dev/null || true); [ -n "$p" ] && "$p" -c pass 2>/dev/null && { PY="$p"; break; }; done
[ -z "$PY" ] && { echo "No working python3 found"; exit 1; }
APP="$HOME/Applications/Claude Live Cam.app"; rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
"$PY" make_icon.py "$APP/Contents/Resources/AppIcon.icns"
cat > "$APP/Contents/Info.plist" <<PL
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Claude Live Cam</string><key>CFBundleDisplayName</key><string>Claude Live Cam</string>
<key>CFBundleIdentifier</key><string>local.claude-live-cam</string><key>CFBundleExecutable</key><string>launch</string>
<key>CFBundleIconFile</key><string>AppIcon</string><key>CFBundlePackageType</key><string>APPL</string><key>CFBundleVersion</key><string>1</string>
<key>LSUIElement</key><true/>
<key>NSCameraUsageDescription</key><string>Claude Live Cam shows the camera to Claude.</string>
<key>NSMicrophoneUsageDescription</key><string>Claude Live Cam listens for your voice.</string>
</dict></plist>
PL
cat > "$APP/Contents/MacOS/launch" <<SH
#!/bin/bash
PROJ="$PROJ"; PY="$PY"; PORT=8765
export PATH="\$HOME/.local/bin:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"
PROFILE="\$HOME/.claude-live-cam/chrome"; mkdir -p "\$PROFILE"
LOG="\$HOME/Library/Logs/claude-live-cam.log"
CHROME="/Applications/Google Chrome.app"; [ -d "\$CHROME" ] || CHROME="/Applications/Microsoft Edge.app"
[ -d "\$CHROME" ] || { osascript -e 'display alert "Claude Live Cam needs Google Chrome (or Edge) installed."'; exit 1; }
[ -f "\$HOME/.claude-live-cam.env" ] && set -a && . "\$HOME/.claude-live-cam.env" && set +a
STARTED=""
if ! curl -s -m 1 "http://127.0.0.1:\$PORT/api/status" >/dev/null; then
  "\$PY" "\$PROJ/server.py" --port \$PORT >>"\$LOG" 2>&1 & SRV=\$!; STARTED=1
  for i in 1 2 3 4 5 6 7 8 9 10; do curl -s -m 1 "http://127.0.0.1:\$PORT/api/status" >/dev/null && break; sleep 0.3; done
fi
open -na "\$CHROME" --args --app="http://localhost:\$PORT" --user-data-dir="\$PROFILE" --window-size=1100,700 --no-first-run --no-default-browser-check
[ -z "\$STARTED" ] && exit 0
sleep 4
while pgrep -f "user-data-dir=\$PROFILE" >/dev/null; do sleep 2; done
kill \$SRV 2>/dev/null
SH
chmod +x "$APP/Contents/MacOS/launch"
touch "$APP"; echo "Built: $APP (python: $PY)"
