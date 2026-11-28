# Native Uninstall & Recovery (D21)
1. Quit `MIRA.app` and stop `mira-daemon`.
2. Run `extension/native-messaging/uninstall_native_host.sh` to remove `org.mira.native_host.json`.
3. Remove `/Applications/MIRA.app`.
4. **Preserve user data:** Keep `~/Library/Application Support/MIRA/`. **Full removal:** Delete `~/Library/Application Support/MIRA/` and MIRA-owned MCP entries only (never delete unrelated user files or third-party certificates).
