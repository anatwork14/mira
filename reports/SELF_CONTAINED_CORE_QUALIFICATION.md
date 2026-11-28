# Self-Contained Python Core Qualification (ND02 / ND14)

- **Artifact:** `dist/native-full/MIRA.app/Contents/Resources/sidecars/mira-core-sidecar/mira-core-sidecar`
- **Architecture:** `Mach-O 64-bit executable arm64` (PyInstaller 6.12.0 `--onedir`, Python 3.11.16)
- **Bundled Assets:** `mira/knowledge`, `mira/dashboard/static/dist` (Hub 2.1)
- **Default Native Data Directory:** `~/.mira/data/{telemetry,knowledge,governance}.db` (overridable via env vars)

## Qualification Results (Docker Stopped, `PATH=/usr/bin:/bin`)
- `/api/health`: `200 OK`
- Knowledge Base Bootstrap: `kb_revision = 167`
- Hybrid GraphRAG Retrieval (`/api/knowledge/search`): `5` hits returned
- Process RSS Memory: `63.5 MB`
- External Homebrew / `/usr/local` dylib dependencies: `0`
