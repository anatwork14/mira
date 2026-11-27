# MIRA Desktop & Unified Platform — Threat Model (D02)

## 1. Assets
- Canonical Knowledge Graph & Trust Database (`knowledge.db`), Telemetry (`telemetry.db`), Signed Receipts.
- Daemon IPC socket & scoped capability tokens.
- Task manifests, HMAC signing keys, OS keychain credentials.
- Demo/local CA private keys (when deep proxy inspection is explicitly enabled).
- Model weights (Qwen GGUF, E5 ONNX) and policy revisions.

## 2. Adversaries & Attack Surfaces
1. **Malicious Websites / Compromised Extensions:** Attempt to spoof `VERIFIED` origin, inject XSS into popup/WebView, or abuse Native Messaging to run arbitrary commands.
2. **Untrusted MCP Servers / Tool Poisoning / Prompt Injection:** Attempt to smuggle instructions in tool descriptions/results or trigger unauthorized tool calls.
3. **Unauthorized Local Processes / IPC Impersonation:** Same-host process connecting to `mira-daemon` UDS/Named Pipe or localhost HTTP port without capability authorization.
4. **Replay & Privilege Escalation:** Reusing old nonces/approvals or asserting `admin` / `TRUSTED` classification in client envelopes.
5. **Path Traversal, Secret Leakage & Cross-Tenant Leakage:** Supplying `../` in artifact paths or leaking cookies/tokens into telemetry/exports.
6. **Policy Downgrade, Model Tampering & Proxy Bypass:** Rolling back ruleset revisions, swapping unverified model binaries, or bypassing explicit proxy via QUIC/direct sockets.

## 3. Trust Boundaries & Mitigations
- **Boundary 1 (Browser Extension <-> `mira-native-host`):** Chrome extension ID allowlist in Native Messaging manifest; strict 4-byte length-prefixed JSON framing (`<= 1 MiB`); zero shell/filesystem commands exposed; zero logs on stdout.
- **Boundary 2 (Clients <-> `mira-daemon` IPC):** UDS `0600` (owner-only) + peer UID verification (`SO_PEERCRED` / `LOCAL_PEERCRED`) + client registration capability scopes (`trust:read`, `knowledge:read`, `assessment:execute`, etc.).
- **Boundary 3 (Untrusted Envelope Fields vs Verified Runtime State):** `SecurityActionEnvelope` separates `client_supplied` context from `verified` runtime fields (`principal`, `policy_revision`, `knowledge_revision`, `inspection_coverage`), which clients cannot forge.
- **Boundary 4 (WebView / Tauri):** Packaged local assets only, strict CSP, restricted Tauri commands, no arbitrary shell/FS access.
- **Boundary 5 (Telemetry & Storage):** Only Core accesses SQLite WAL; `_validate_privacy_safe()` blocks raw secrets/cookies/prompts.

## 4. Residual Risks & Explicit Limitations
- A malicious process running under the **same OS user identity** as `mira-daemon` can potentially inspect same-UID memory or impersonate same-UID sockets unless OS-level code-signing/entitlements are enforced (documented for macOS/Windows).
- Explicit proxy and MV3 extension do not intercept OS-wide non-HTTP/QUIC traffic or pinned TLS without explicit TLS trust.
