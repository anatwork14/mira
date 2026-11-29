#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="$ROOT/dist/${MIRA_BUNDLE_SUBDIR:-native-full}"
APP_DIR="$OUT_DIR/MIRA.app"
DMG_PATH="$OUT_DIR/${MIRA_DMG_NAME:-MIRA-0.9.0-desktop-preview-full-macos-arm64.dmg}"

rm -rf "$APP_DIR" "$DMG_PATH"
mkdir -p "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources/dist" "$APP_DIR/Contents/Resources/extension" "$APP_DIR/Contents/Resources/sidecars"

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
PLIST

# 1. Native Rust Mach-O ARM64 binaries
cp "$ROOT/desktop/src-tauri/target/release/mira-desktop" "$APP_DIR/Contents/MacOS/mira-desktop"
for bin in mira-daemon mira-native-host mira-mcp-server mira-mcp-gateway mira-mcp-synthetic-upstream; do
  cp "$ROOT/native/target/release/$bin" "$APP_DIR/Contents/MacOS/$bin"
done

# 2. Native llama.cpp Metal server
cp "$ROOT/.build/llama.cpp/build/bin/llama-server" "$APP_DIR/Contents/Resources/sidecars/llama-server"

# 3. Self-contained PyInstaller onedir sidecars (Core, Proxy, Embedding)
for sc in mira-core-sidecar mira-proxy-sidecar mira-embedding-sidecar; do
  cp -R "$ROOT/.build/sidecars/$sc" "$APP_DIR/Contents/Resources/sidecars/$sc"
done

# 4. Static frontend, unpacked MV3 extension, licenses, manifest
cp -R "$ROOT/mira/dashboard/static/dist/." "$APP_DIR/Contents/Resources/dist/"
cp "$ROOT/extension/manifest.json" "$ROOT/extension/popup.html" "$ROOT/extension/options.html" "$APP_DIR/Contents/Resources/extension/"
cp -R "$ROOT/extension/dist" "$APP_DIR/Contents/Resources/extension/dist"
cp "$ROOT/LICENSE" "$APP_DIR/Contents/Resources/LICENSE"
cp "$ROOT/dist/mira-tester-bundle-beta3/MODEL_MANIFEST.json" "$APP_DIR/Contents/Resources/MODEL_MANIFEST.json"

# 5. Ad-hoc signature (no Apple Developer ID credentials on host)
codesign --force --deep --sign - "$APP_DIR"
codesign --verify --deep --strict "$APP_DIR"

# 6. Build compressed DMG
STAGE_DIR="$(mktemp -d)"
cp -R "$APP_DIR" "$STAGE_DIR/MIRA.app"
ln -s /Applications "$STAGE_DIR/Applications"
cp "$ROOT/LICENSE" "$STAGE_DIR/LICENSE.txt"
hdiutil create -volname "MIRA 0.9.0-desktop-preview-full" -srcfolder "$STAGE_DIR" -ov -format UDZO "$DMG_PATH" >/dev/null
rm -rf "$STAGE_DIR"

otool -L "$APP_DIR/Contents/Resources/sidecars/llama-server"
shasum -a 256 "$DMG_PATH"
du -sh "$APP_DIR" "$DMG_PATH"
