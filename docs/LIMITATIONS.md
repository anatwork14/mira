# MIRA Known Limitations

1. **Network Boundary:** Explicit HTTP/HTTPS proxy only. QUIC/HTTP3, pinned TLS, WebSockets, and non-HTTP TCP/UDP are unsupported and reported explicitly rather than bypassed.
2. **Local Installation Blocking:** MIRA blocks unauthorized software downloads at the proxy; preventing local execution or installation of pre-existing binaries requires MDM/EDR integration.
3. **Platform Qualification:** Live personal deployment and endpoint inventory have been verified on macOS and the 5-container Docker lab; native Linux and Windows personal deployments are currently unverified.
4. **Enterprise Identity & Scale:** External corporate OIDC IdP integration, multi-hour real-internet enterprise soak testing, and multi-node distributed control-plane clustering remain post-beta work.
5. **Local Receipt Hash Chains:** Ed25519 signatures authenticate issued receipts, but a local-only hash chain cannot prevent tail truncation by an attacker with full local disk write access without external checkpointing.
6. **Reviews:** Internal agent cross-reviews documented in `reports/` are engineering audits, not external third-party security certifications.
