#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="$ROOT/dist/native"
APP_DIR="$OUT_DIR/MIRA.app"
DMG_PATH="$OUT_DIR/MIRA-0.9.0-desktop-preview-macos-arm64.dmg"

rm -rf "$APP_DIR" "$DMG_PATH"
mkdir -p "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources/dist" "$APP_DIR/Contents/Resources/extension" "$APP_DIR/Contents/Resources/core"

cat > "$APP_DIR/Contents/Info.plist" << 'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>MIRA</string>
  <key>CFBundleDisplayName</key><string>MIRA Desktop</string>
  <key>CFBundleIdentifier</key><string>org.mira.desktop</string>
  <key>CFBundleVersion</key><string>0.9.0-desktop-preview</string>
  <key>CFBundleShortVersionString</key><string>0.9.0-desktop-preview</string>
  <key>CFBundleExecutable</key><string>mira-desktop</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST

cp "$ROOT/desktop/src-tauri/target/release/mira-desktop" "$APP_DIR/Contents/MacOS/mira-desktop"
for bin in mira-daemon mira-native-host mira-mcp-server mira-mcp-gateway mira-mcp-synthetic-upstream; do
  cp "$ROOT/native/target/release/$bin" "$APP_DIR/Contents/MacOS/$bin"
done

cp -R "$ROOT/mira/dashboard/static/dist/." "$APP_DIR/Contents/Resources/dist/"
cp "$ROOT/extension/manifest.json" "$ROOT/extension/popup.html" "$ROOT/extension/options.html" "$APP_DIR/Contents/Resources/extension/"
cp -R "$ROOT/extension/dist" "$APP_DIR/Contents/Resources/extension/dist"
rsync -a --exclude '__pycache__' --exclude '*.pyc' "$ROOT/mira" "$APP_DIR/Contents/Resources/core/"
cp "$ROOT/LICENSE" "$APP_DIR/Contents/Resources/LICENSE"
cp "$ROOT/dist/mira-tester-bundle-beta3/MODEL_MANIFEST.json" "$APP_DIR/Contents/Resources/MODEL_MANIFEST.json"

# Ad-hoc local development signature (no Developer ID credentials present)
codesign --force --deep --sign - "$APP_DIR"
codesign --verify --deep --strict "$APP_DIR"

# Create DMG
STAGE_DIR="$(mktemp -d)"
cp -R "$APP_DIR" "$STAGE_DIR/MIRA.app"
ln -s /Applications "$STAGE_DIR/Applications"
cp "$ROOT/LICENSE" "$STAGE_DIR/LICENSE.txt"
hdiutil create -volname "MIRA 0.9.0-desktop-preview" -srcfolder "$STAGE_DIR" -ov -format UDZO "$DMG_PATH" >/dev/null
rm -rf "$STAGE_DIR"

shasum -a 256 "$DMG_PATH"
du -sh "$APP_DIR" "$DMG_PATH"
