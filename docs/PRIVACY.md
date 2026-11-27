# MIRA Privacy Guarantees

- **Zero Raw Secret Persistence:** `redact_secrets()`, `sanitize_headers_for_telemetry()`, and `ReceiptLedger` privacy validation strip API keys, Bearer tokens, cookies, and raw payloads before writing to SQLite, WAL, observation graphs, or receipts.
- **Local-First Execution:** `Qwen3.5-0.8B` and `multilingual-e5-small` run locally; no traffic or telemetry is sent to external cloud services.
- **Private Knowledge Isolation:** `PackVisibility.PRIVATE` and `PrivateOrgKnowledgeManager` strictly isolate organizational knowledge from public exports and shared indexes.
- **Endpoint Inventory Boundaries:** `MacOSInventoryConnector` reads only package metadata and allowlisted `.app` plists, rejecting symlink escapes and never scanning user documents, clipboard, passwords, or browser history.
