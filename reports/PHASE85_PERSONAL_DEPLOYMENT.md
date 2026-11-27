# MIRA Phase 8.5 — Personal Deployment Report (H03 / H04 / H10)

## Personal Explicit Proxy (`mira/deploy/personal_proxy.py`)

- **Deployment Profiles:** `docker_lab`, `personal_explicit`, `managed_reserved`.
- **Runtime Profiles:** `lite` (deterministic policy + exact/BM25/graph, no LLM), `balanced` (recommended for personal use: `Qwen3.5-0.8B`, E5, adaptive retrieval, dynamic trust, temporal intelligence), `advanced` (adds agent security, knowledge management, exposure analysis).
- **Safety Guarantees:** Never auto-installs root CAs or modifies system-wide network settings; provides explicit user-controlled `security add-trusted-cert` / `delete-certificate` and `HTTP_PROXY`/`HTTPS_PROXY` commands; verifies live TCP listener & CA presence before reporting `running`.

## Endpoint Inventory Connector (`mira/connectors/macos_inventory.py`)

- **Read-Only Scope:** Collects Python package metadata (`importlib.metadata`) and explicitly allowlisted macOS `.app/Contents/Info.plist` entries (with ancestor symlink rejection and resolved containment checks).
- **Observed Run:** Collected `50` Python package inventory records on macOS without scanning user documents, clipboard, passwords, or browser histories.
