# Native Isolation Security Audit (D09, D23)

- **IPC & Socket Boundaries:** `mira-daemon` binds UDS `0600` (owner-only), verifies peer UID, and enforces capability-scoped tokens (`UNAUTHORIZED` / `missing capability scope` on invalid/escalated calls).
- **Bundle Hygiene:** Verified `MIRA.app` contains zero `.git`, zero `node_modules`, zero `.venv`, zero signing keys, and zero MoMo data.
- **Residual Risk:** Same-UID OS processes can access same-UID resources without Apple Developer ID hardened runtime + entitlements.
