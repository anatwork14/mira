# MIRA Phase 8 — Live Docker Qualification Report (K14)

**Docker Stack:** `mira-proxy`, `mira-llm` (`Qwen3.5-0.8B`), `mira-dashboard`, `mira-synthetic-target`, `mira-lab-client`

## Live Qualification Results

- **Phase 8 (`docker/qualify_8.py`):** **6 / 6 PASSED**
  - `k14_1_valid_signed_pack_import`: Ed25519 signed K02 pack activated (`policy_activated=False`)
  - `k14_2_invalid_signature_rejected`: Tampered signature rejected
  - `k14_3_unknown_publisher_rejected`: Untrusted publisher rejected
  - `k14_4_private_isolation_and_revocation`: Private pack isolated from public queries (`pub=0, priv=1`); revoked pack records invalidated (`revoked=0`)
  - `k14_5_dashboard_k10_and_k09_feedback`: `/api/knowledge/sources`, `/api/knowledge/health`, `/api/feedback` submit & review (`ACCEPTED`) verified
  - `k14_6_proxy_stable_during_updates`: Live HTTPS proxy flow returned `200`
- **Phase 7 Regression (`docker/qualify_7.py`):** **8 / 8 PASSED**
- **Phase 6B Regression (`docker/qualify_6b.py`):** **5 / 5 PASSED**
- **Phase 6A Regression (`docker/qualify_6a.py`):** **7 / 7 PASSED**
- **v0.1 MVP Regression (`docker/qualify_live.py`):** **12 / 12 PASSED**

**Cumulative Live Docker Qualification:** **38 / 38 PASSED**
