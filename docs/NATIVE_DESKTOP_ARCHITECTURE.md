# MIRA Native Desktop Architecture (D02, D27)
- **Bundle Layout (`MIRA.app`):** Immutable Mach-O ARM64 binaries in `Contents/MacOS/` (`mira-desktop`, `mira-daemon`, `mira-native-host`, `mira-mcp-server`, `mira-mcp-gateway`, `mira-mcp-synthetic-upstream`), static Hub 2.1 in `Resources/dist/`, unpacked MV3 extension in `Resources/extension/`, Python Core in `Resources/core/`.
- **Mutable Runtime Data:** Stored outside the signed `.app` bundle in platform application data directories (`~/Library/Application Support/MIRA/` or `MIRA_DATA_DIR`), never inside `MIRA.app`.
