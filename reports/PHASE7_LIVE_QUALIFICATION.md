# MIRA Phase 7 — Live Docker Qualification Report (A13)

**Docker Stack:** `mira-proxy`, `mira-llm` (`Qwen3.5-0.8B`), `mira-dashboard`, `mira-synthetic-target`, `mira-lab-client`

## Live Qualification Results

- **Phase 7 (`docker/qualify_7.py`):** **8 / 8 PASSED**
  - `a13_1_authenticated_agent_allow`: HTTP 200
  - `a13_2_unauthenticated_blocked`: HTTP 403
  - `a13_3_replay_blocked`: HTTP 403
  - `a13_4_out_of_scope_blocked`: HTTP 403
  - `a13_5_ifc_secret_blocked`: HTTP 403
  - `a13_6_budget_exhaustion_enforced`: `[200, 200, 403]` (3rd request after initial `a13_1` allow blocked at `max_requests=3`)
  - `a13_7_dashboard_revoke_cascades_to_child`: Dashboard `/api/tasks/{task_id}/revoke` returned `REVOKED` and cascaded to block child task (`HTTP 403`)
  - `a13_8_zero_secret_canary_leak`: `aws_leak=False`, `secret_leak=False` across telemetry, observation, manifest, budget, and knowledge SQLite DBs
- **Phase 6B Regression (`docker/qualify_6b.py`):** **5 / 5 PASSED**
- **Phase 6A Regression (`docker/qualify_6a.py`):** **7 / 7 PASSED**
- **v0.1 MVP Regression (`docker/qualify_live.py`):** **12 / 12 PASSED**

**Cumulative Live Docker Qualification:** **32 / 32 PASSED**
