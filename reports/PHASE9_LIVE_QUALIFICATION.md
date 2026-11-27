# MIRA Phase 9 — Live Enterprise Pilot Qualification Report (E13)

**Docker Stack:** `mira-proxy`, `mira-llm` (`Qwen3.5-0.8B`), `mira-dashboard`, `mira-synthetic-target`, `mira-lab-client`

## Live Qualification Results

- **Phase 9 (`docker/qualify_9.py`):** **5 / 5 PASSED**
  - `e13_1_two_tenant_storage_isolated`: Separate isolated tenant DB paths (`tenant-alpha`, `tenant-beta`)
  - `e13_2_rbac_default_deny_and_separation`: `STANDARD_USER` denied `policy:publish`; `SECURITY_ADMIN` allowed
  - `e13_3_signed_bundle_and_anti_rollback`: Ed25519 signed bundle activated; v1 rollback blocked
  - `e13_4_governance_and_receipt_verified`: Human-approved software request + Ed25519-signed receipt verified
  - `e13_5_live_docker_enterprise_hub_and_proxy`: Live `/enterprise` UI (`200`), `/api/enterprise/overview` (`200`), clean HTTPS (`200`), and `Qwen3.5-0.8B` prompt-injection block (`403`)
- **Phase 8 Regression (`docker/qualify_8.py`):** **6 / 6 PASSED**
- **Phase 7 Regression (`docker/qualify_7.py`):** **8 / 8 PASSED**
- **Phase 6B Regression (`docker/qualify_6b.py`):** **5 / 5 PASSED**
- **Phase 6A Regression (`docker/qualify_6a.py`):** **7 / 7 PASSED**
- **v0.1 MVP Regression (`docker/qualify_live.py`):** **12 / 12 PASSED**

**Cumulative Live Docker Qualification:** **43 / 43 PASSED**
