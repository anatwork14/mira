# Native Installation Acceptance (D16, D17, D22)

**Artifact:** `/Users/teobun/Desktop/workspace/projects/mira/dist/native/MIRA-0.9.0-desktop-preview-macos-arm64.dmg` (`13M`)  
**SHA-256:** `8e5a01c161ddfb2be4890f8e939d4727cc535067f`  
**App Bundle:** `/Users/teobun/Desktop/workspace/projects/mira/dist/native/MIRA.app` (`35M`)

## Verified Clean Install & Execution (`qualify_milestone_d_native.py`)
1. Stopped all Docker containers (`docker_running_containers: 0`).
2. Mounted DMG via `hdiutil attach`, copied `MIRA.app` to clean temp directory, detached DMG via `hdiutil detach`.
3. Verified all 6 Mach-O binaries are `arm64`.
4. Launched installed `MIRA.app/Contents/MacOS/mira-desktop` cleanly (`installed_app_launched: true`).
5. Verified packaged Core (`kb_rev: 167`), `mira-daemon`, DNR compiler (`1` rule), and `mira-mcp-server` (`core_reachable: true`) with zero Docker containers running.
