#!/usr/bin/env bash
set -euo pipefail
EXT_ID="${1:-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa}"
HOST_BIN="${2:-$(cd "$(dirname "$0")/../../native/target/debug" && pwd)/mira-native-host}"
TARGET_DIR="$HOME/Library/Application Support/Google/Chrome/NativeMessagingHosts"
mkdir -p "$TARGET_DIR"
sed -e "s|__MIRA_NATIVE_HOST_BIN__|$HOST_BIN|g" -e "s|__MIRA_EXTENSION_ID__|$EXT_ID|g" \
  "$(dirname "$0")/org.mira.native_host.json.template" > "$TARGET_DIR/org.mira.native_host.json"
echo "Installed $TARGET_DIR/org.mira.native_host.json"
