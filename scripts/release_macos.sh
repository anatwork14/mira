#!/usr/bin/env bash
# E08 Reproducible macOS Release Pipeline (Ad-Hoc or Developer ID + Hardened Runtime + Notarization)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP_DIR="$ROOT/dist/native-full/MIRA.app"
DMG_PATH="$ROOT/dist/native-full/MIRA-0.9.0-desktop-preview-full-macos-arm64.dmg"
ENTITLEMENTS="$ROOT/desktop/src-tauri/entitlements.plist"
MANIFEST="$ROOT/dist/native-full/RELEASE_MANIFEST.json"

if [ ! -d "$APP_DIR" ]; then
  echo "ERROR: $APP_DIR not found. Run scripts/build_macos_full_bundle.sh first." >&2
  exit 1
fi

SIGN_MODE="LOCAL_AD_HOC_SIGNED_ONLY"
if [ -n "${APPLE_DEVELOPER_ID:-}" ]; then
  echo "=== Signing with Developer ID + Hardened Runtime ==="
  codesign --force --deep --options runtime --entitlements "$ENTITLEMENTS" --sign "$APPLE_DEVELOPER_ID" "$APP_DIR"
  codesign --verify --deep --strict "$APP_DIR"
  SIGN_MODE="DEVELOPER_ID_SIGNED"
  STAGE_DIR="$(mktemp -d)"
  cp -R "$APP_DIR" "$STAGE_DIR/MIRA.app"
  ln -s /Applications "$STAGE_DIR/Applications"
  cp "$ROOT/LICENSE" "$STAGE_DIR/LICENSE.txt"
  hdiutil create -volname "MIRA 0.9.0-desktop-preview-full" -srcfolder "$STAGE_DIR" -ov -format UDZO "$DMG_PATH" >/dev/null
  rm -rf "$STAGE_DIR"
  if [ -n "${APPLE_NOTARY_PROFILE:-}" ]; then
    echo "=== Submitting DMG for Apple Notarization ==="
    xcrun notarytool submit "$DMG_PATH" --keychain-profile "$APPLE_NOTARY_PROFILE" --wait
    xcrun stapler staple "$DMG_PATH"
    spctl --assess --type open --context context:primary-signature -v "$DMG_PATH"
    SIGN_MODE="DEVELOPER_ID_NOTARIZED"
  fi
else
  echo "=== No APPLE_DEVELOPER_ID set; retaining ad-hoc signature ==="
  codesign --force --deep --sign - "$APP_DIR"
  codesign --verify --deep --strict "$APP_DIR"
fi

DMG_SHA256="$(shasum -a 256 "$DMG_PATH" | awk '{print $1}')"
python3 "$ROOT/scripts/generate_sbom.py"

cat > "$MANIFEST" << JSON
{
  "product": "MIRA Desktop",
  "version": "0.9.0-desktop-preview",
  "architecture": "aarch64-apple-darwin",
  "signing_verdict": "$SIGN_MODE",
  "dmg_file": "$(basename "$DMG_PATH")",
  "dmg_sha256": "$DMG_SHA256"
}
JSON

echo "Release manifest written: $MANIFEST ($SIGN_MODE)"
