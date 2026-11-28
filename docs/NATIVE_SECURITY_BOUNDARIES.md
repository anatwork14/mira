# Native Security Boundaries (D09)
- UDS IPC (`0600`, peer UID check, capability-scoped tokens) replaces Docker internal networking for local desktop/extension/MCP clients.
- Residual Risk: Same-UID OS processes can access same-UID sockets/memory unless OS code-signing entitlements are enforced.
- Root CA auto-install and silent system proxy modification remain disabled by policy.
