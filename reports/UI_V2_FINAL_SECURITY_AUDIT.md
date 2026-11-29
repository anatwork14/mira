# MIRA Intelligence Hub 2.0 — Final Security Audit (QA06–QA09)

**Candidate:** `v0.8.0-beta.3`  
**Verified By:** `tests/test_hub_v2.py`, `bash scripts/ci_check.sh` (`355/355`), live Docker qualifications (`43/43`)

## 1. Authorization & Mutating Endpoints (QA09)

- When `MIRA_ADMIN_TOKEN` is configured, unauthorized `POST` mutations to:
  - `/api/tasks/{task_id}/revoke`
  - `/api/knowledge/packs/revoke`
  - `/api/feedback/{feedback_id}/review`
  all fail closed with **HTTP `401 Unauthorized`** (verified in `test_qa07_bounded_retention_and_qa09_admin_auth`).
- Non-mutating endpoints (`/api/lab/assess`, `/api/policy/simulate`, `/api/knowledge/adaptive`) do not alter active proxy policy state (`43/43` live qualification invariant preserved).

## 2. Privacy & Secret Redaction (QA08)

- `TelemetryStore._validate_privacy_safe()` rejects raw secret material, authorization tokens, and sensitive payload patterns before persisting to `request_traces` or `structured_logs`.
- Live Docker qualification (`qualify_live.py`, `qualify_6b.py`, `qualify_7.py`) confirmed zero secret canary leakage across proxy responses, observation graph, and dashboard APIs.

## 3. Bounded Storage Retention (QA07)

- Verified in `test_qa07_bounded_retention_and_qa09_admin_auth`:
  - Inserting `510` traces into `request_traces` stays capped at `<= 500` rows.
  - Inserting `2,010` logs into `structured_logs` stays capped at `<= 2,000` rows.

## 4. Network & Container Boundaries

- `mira-dashboard` binds exclusively to `127.0.0.1:8088:8088` on host loopback.
- `mira-synthetic-target` remains isolated on `target_net` (`internal: true`).
- `mira-dashboard` serves security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, CSP) verified in `tests/test_hub_v2.py`.
