# MIRA Desktop & Unified Platform — Architecture Decision Records (D01)

All 18 ADRs for `v0.9.0-desktop-preview` are indexed here and detailed in [ADR-001-to-018.md](ADR-001-to-018.md).

1. **ADR-001:** Tauri 2 shell instead of full UI rewrite.
2. **ADR-002:** Independent Rust daemon (`mira-daemon`) supervising lifecycle & IPC.
3. **ADR-003:** Python Intelligence Core preservation (no full Rust rewrite).
4. **ADR-004:** Authenticated local IPC (Unix Domain Sockets on macOS/Linux, Named Pipes on Windows).
5. **ADR-005:** Browser Native Messaging (`mira-native-host` in Rust).
6. **ADR-006:** Browser declarative enforcement (`declarativeNetRequest` in Milestone B).
7. **ADR-007:** MCP protocol compatibility via official `rmcp` Rust SDK (`3.x` / `0.x` verified).
8. **ADR-008:** MCP Server (Milestone A, read-only) vs MCP Gateway (Milestone B, mediated execution).
9. **ADR-009:** Unified Security Action Envelope & Decision Contract (`D03–D05`).
10. **ADR-010:** Independent authorization (assessment != authorization != enforcement).
11. **ADR-011:** Canonical SQLite WAL database ownership inside Core only.
12. **ADR-012:** Shared single-instance Qwen & E5 model lifecycle.
13. **ADR-013:** Explicit user consent for background monitoring, permissions, and TLS.
14. **ADR-014:** Native process isolation boundaries (explicit OS user/socket limits).
15. **ADR-015:** Docker reference deployment compatibility preserved.
16. **ADR-016:** Native packaging (macOS Apple Silicon first, Windows x86-64 separate).
17. **ADR-017:** Signed update architecture (no silent policy changes).
18. **ADR-018:** Cross-platform native qualification gates (no cross-OS extrapolation).
