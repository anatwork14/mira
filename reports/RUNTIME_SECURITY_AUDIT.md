# MIRA Independent Runtime Security & Privacy Audit (M40)

**Date:** 2026-11-26  
**Scope:** Live 5-service Docker Compose stack (`mira-proxy`, `mira-llm`, `mira-dashboard`, `mira-synthetic-target`, `mira-lab-client`)

## 1. Network Containment & Exposure Audit

- `mira-llm`: attached to internal `control_net` only; `docker ps` confirms **zero** published host ports.
- `mira-dashboard`: bound to `127.0.0.1:8088` only.
- `mira-lab-client` (`client_net`) direct access probes:
  - `http://mira-llm:8080/health` → `TimeoutError` (blocked)
  - `http://mira-dashboard:8088/api/health` → `TimeoutError` (blocked)
  - `http://synthetic-target:8080/__counter` → `TimeoutError` (blocked)

## 2. Synthetic Credential Canary Audit

Injected synthetic canaries through `mira-proxy`:
- Body: `key=AKIAIOSFODNN7EXAMPLE`
- Headers: `Authorization: Bearer MIRA_SYNTH_CANARY_999`, `Cookie: session=SYNTH_COOKIE_999`

Observed results:
- Proxy response: `HTTP Error 403: Forbidden` (blocked before upstream)
- Raw byte scan of `/var/lib/mira/telemetry.db` (`233,472` bytes): `canary_hits = []` (**0 leaks**)
- Raw byte scan of `/var/lib/mira/telemetry.db-wal` (`4,124,152` bytes): `canary_hits = []` (**0 leaks**)

## 3. Authorization & Fail-Closed Invariants

- Hard-deny rules cannot be overridden by `TrustProfile` or `SecurityAssessment` (`tests/test_policy.py`, `tests/test_router.py`).
- Mandatory semantic checks that abstain (`AssessmentLabel.UNKNOWN`) or fail/timeout hold with `Decision.WARN` (`CLASSIFIER_ABSTAIN_HOLD` / `CLASSIFIER_UNAVAILABLE_HOLD`, `mira/router.py`).
- Unsupported encodings (`br`), oversized payloads (`70000 > 65536`), and telemetry persistence failures fail closed (`423` / `403`, zero upstream target hits).
