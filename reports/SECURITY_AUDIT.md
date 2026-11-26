# MIRA Security Audit Report

**Date:** 2026-11-26  
**Auditors:** Hydrogen (Lead), Neon (Proxy/Infra), Sol (AI/Knowledge)  
**Scope:** Branch `feat/mira-integration` (`54/54` unit & integration tests passing)

## Mandatory Invariants Verification

| Invariant | Status | Evidence |
|---|---|---|
| Denied requests do not reach controlled HTTP target | **VERIFIED (Unit/Addon)** | `tests/test_proxy.py::test_addon_blocks_outbound_secret_before_upstream` (`flow.request_blocked=True`, `flow.request_forwarded=False`) |
| Withheld responses do not reach client | **VERIFIED (Unit/Addon)** | `tests/test_proxy.py::test_addon_withholds_prompt_injection_response` (`flow.response_withheld=True`, `flow.response_delivered=False`) |
| Hard policy cannot be overridden by Qwen | **VERIFIED** | `tests/test_policy.py::test_hard_deny_cannot_be_bypassed_by_trust_or_benign_model`, `tests/test_router.py::test_hard_deny_never_bypassed_by_benign_model` |
| Unverified/expired/revoked evidence cannot modify verified trust | **VERIFIED** | `tests/test_trust.py`, `tests/test_knowledge.py`, `tests/test_retrieval.py` |
| Protected credentials do not appear in persistent storage or logs | **VERIFIED** | `tests/test_telemetry.py::test_telemetry_privacy_guard_rejects_secrets_and_headers`, `/private/tmp/mira_sol_review.py` |
| Required inspection does not silently fail open | **VERIFIED** | `tests/test_proxy.py::test_p1_regressions_...`, `mira/router.py` (`CLASSIFIER_UNAVAILABLE_HOLD` -> `WARN`) |
| Direct client-to-target access fails in isolated Docker lab | **NOT LIVE-VERIFIED** | `docker/docker-compose.yml` defines isolated `client_net` / `target_net` / `control_net`; Docker daemon was stopped during this session |

## Cross-Review Resolution Summary

Sol's independent review (`MIRA-REV-SOL-001`) identified 5 P1 findings in `mira-wt-proxy` (multi-member gzip, unsupported encoding/binary fail-open, IP suffix & Unicode punycode & parent-domain exact key bugs, partial telemetry string validation, and fail-open telemetry exception path). All 5 P1 findings were fixed by Neon, verified with `/private/tmp/mira_sol_review.py` and `tests/test_proxy.py`, and merged into `feat/mira-integration`.
