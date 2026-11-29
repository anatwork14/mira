# Native Browser Integration Report (D11)

- **Packaged Extension:** `MIRA.app/Contents/Resources/extension/` (MV3 TypeScript + `declarativeNetRequest`).
- **Native Messaging Host:** `MIRA.app/Contents/MacOS/mira-native-host` (ARM64 Mach-O, 4-byte length-prefixed JSON, explicit `allowed_origins` template, no wildcards).
- **Verified:** Real unpacked extension loaded in Chromium (`ojkbdgfjdokpgipholdbekdpcfceeklm`), DNR rule blocking verified with target counter `allowed=1`, `blocked=0`.
