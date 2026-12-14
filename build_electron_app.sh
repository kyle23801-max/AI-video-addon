#!/bin/bash
# Builds ~/Applications/Claude Live Cam (Electron).app from the local Electron runtime.
set -e; cd "$(dirname "$0")/electron"
[ -d node_modules/electron/dist/Electron.app ] || npm install --save-dev electron@33
APP="$HOME/Applications/Claude Live Cam (Electron).app"; rm -rf "$APP"
cp -R node_modules/electron/dist/Electron.app "$APP"
R="$APP/Contents/Resources"; mkdir -p "$R/app"; cp main.js preload.js package.json "$R/app/"
ICON=$(ls "$HOME/Applications/Claude Live Cam.app/Contents/Resources/"*.icns 2>/dev/null | head -1); [ -n "$ICON" ] && cp "$ICON" "$R/electron.icns"
P="$APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleName 'Claude Live Cam'" -c "Set :CFBundleDisplayName 'Claude Live Cam'" -c "Set :CFBundleIdentifier com.claudelivecam.app" "$P"
/usr/libexec/PlistBuddy -c "Add :NSCameraUsageDescription string 'Claude Live Cam uses the camera so Claude can see.'" -c "Add :NSMicrophoneUsageDescription string 'Claude Live Cam listens for Hey Claude.'" -c "Add :NSScreenCaptureUsageDescription string 'Claude Live Cam shows Claude your screen when you switch to Screen.'" "$P" 2>/dev/null || true
codesign --force --deep --sign - "$APP" 2>&1 | tail -1
echo "Built: $APP"
