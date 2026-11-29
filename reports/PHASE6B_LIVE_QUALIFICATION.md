# Phase 6B Live Docker Qualification Report (T12)

**Date:** 2026-11-27  
**Docker Stack:** `mira-proxy`, `mira-llm` (`Qwen3.5-0.8B-Q4_0`), `mira-dashboard`, `mira-synthetic-target`, `mira-lab-client`

## 1. Phase 6B Live Tests (`python3 docker/qualify_6b.py` — 5/5 PASSED)

| Test | Scenario | Result | Observed Evidence |
|---|---|---|---|
| `t12_1_session_sequence_blocked` | Verified session `mira-lab-client`: `/prompt-injection` then AWS canary `/upload` | **PASS** | Both `403` |
| `t12_2_interleaved_session_isolated` | Interleaved `clean-client-b` `/ok` | **PASS** | `200 OK` (`53 bytes`) |
| `t12_3_security_inbox_populated` | `GET /api/inbox` on `mira-dashboard` | **PASS** | `case_count = 2` |
| `t12_4_policy_simulator_non_mutating` | `POST /api/simulator/run` (`denylisted_hosts=["target.local"]`) then live `GET /ok` | **PASS** | `sim_total=200`, `newly_denied=188`, live `/ok` still `200` |
| `t12_5_observation_graph_bounded_no_leak` | Inspect `/var/lib/mira/observation_graph.db` | **PASS** | `obs_count = 8`, `canary_leaked = False` |

## 2. Regression Suites (Zero Regressions)
- `python3 docker/qualify_6a.py` → **7/7 PASSED**
- `python3 docker/qualify_live.py` → **12/12 PASSED**
- `.venv/bin/python -m pytest tests/ benchmarks/test_live_qualification.py -q` → **159/159 PASSED**
