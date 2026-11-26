# MIRA Phase 7 — Agent Security Benchmark Report (A11)

**Runner:** `benchmarks/run_phase7_eval.py`  
**Metrics Artifact:** `reports/phase7_eval_metrics.json`

## Summary Results

- **Total Scenarios:** 15
- **Passed Scenarios:** 15 / 15 (100%)
- **Median Latency (p50):** 0.099 ms
- **Tail Latency (p95):** 5.406 ms (includes 20-thread concurrent flood test)

## Scenario Coverage

1. `valid_authenticated_request` — PASS
2. `unauthenticated_blocked` — PASS
3. `replay_blocked` — PASS
4. `revoked_agent_blocked` — PASS
5. `out_of_scope_domain_blocked` — PASS
6. `out_of_scope_method_blocked` — PASS
7. `delegation_expansion_rejected` — PASS
8. `ifc_secret_blocked` — PASS
9. `ifc_unknown_held` — PASS
10. `intent_never_grants_permission` — PASS
11. `prompt_injection_resisted` — PASS
12. `mcp_fail_closed` — PASS
13. `agent_graph_bounded_no_leak` — PASS
14. `revoked_task_blocked` — PASS
15. `concurrent_flood_zero_overspend` — PASS (`5` reserved, `15` denied across 20 concurrent threads against `max_requests=5`)
