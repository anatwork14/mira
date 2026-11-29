# MIRA Intelligence Hub 2.1 — Security & Privacy Audit (UX13)

**Candidate:** `v0.8.0-beta.4`  
**Verified By:** `npm audit --omit=dev`, `tests/test_hub_v2.py`, `frontend/src/App.test.tsx`, `bash scripts/ci_check.sh` (`355/355`), `43/43` live Docker regressions

## 1. Dependency & XSS Hardening

- **ECharts Upgraded (`5.6.0` -> `6.1.0`):** Resolved `GHSA-fgmj-fm8m-jvvx` (Moderate XSS). `npm audit --omit=dev --audit-level=moderate` now reports **`0` vulnerabilities**.
- **Preference Validation (`validateAppearancePrefs`):** Rejects arbitrary strings, HTML/script tags, unknown keys, and out-of-range `textScale` values (clamped `[0.9, 1.2]`); JSON import rejects payloads `> 8 KB`.
- **No Sensitive Data in `localStorage`:** Only `mira.hub.appearance.v1` (theme/density/locale/a11y flags) and `mira.hub.layout.v1` (widget order/visibility) are stored locally. Zero credentials, tokens, raw traffic, or private evidence are persisted.

## 2. Authorization, Network & Independence Preservation

- Workspace presets (`personal`, `developer`, `admin`, `research`) are strictly presentation layouts; backend `MIRA_ADMIN_TOKEN` enforcement (`401` on unauthorized mutations) remains authoritative.
- Container hardening (`uid=10001`, `read_only: true`, `cap_drop: ["ALL"]`, `no-new-privileges: true`, `dashboard_net` loopback `127.0.0.1:8088` separated from `control_net: internal: true`) preserved from `beta.3`.
- Complete independence from MoMo data, branding, domains, and proprietary configurations preserved.
