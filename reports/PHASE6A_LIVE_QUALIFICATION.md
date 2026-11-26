# Phase 6A Live Docker Qualification Report (U12)

**Date:** 2026-11-26  
**Branch:** `feat/mira-6a-integration`  
**Docker Stack:** `mira-proxy`, `mira-llm` (`Qwen3.5-0.8B-Q4_0`), `mira-dashboard`, `mira-synthetic-target`, `mira-lab-client`

## 1. Phase 6A Software Intelligence Live Tests (`python3 docker/qualify_6a.py` — 7/7 PASSED)

| Test | Scenario | HTTP Status | Target `/__counter` |
|---|---|---|---|
| `u12_1_authorized_download` | Authorized `demo-cli-1.2.4.tar.gz` (`engineering`) | `200` | `0 → 1` |
| `u12_2_unofficial_source_blocked` | Unofficial source `blocked.target.local` | `403` | `1 → 1` (`0` upstream) |
| `u12_3_multi_product_same_domain` | Multi-product `other-app-2.0.0.tar.gz` on `target.local` | `200` | `1 → 2` |
| `u12_4_vulnerable_version_blocked` | Known vulnerable `demo-cli-1.2.3.tar.gz` (`CVE-2026-9999`) | `403` | `2 → 3` (withheld) |
| `u12_5_unknown_software_held` | Unknown artifact `unknown-tool.bin` | `423` (`WARN`) | `3 → 4` (withheld) |
| `u12_6_department_restricted_blocked` | `finance` requesting `engineering`-only `demo-cli` | `403` | `4 → 5` (withheld) |
| `u12_7_normal_traffic_and_secret_invariant` | Clean HTTPS `200` + AWS canary `403` | `200` / `403` | `5 → 6` (`0` on canary) |

## 2. Regression Qualification (`python3 docker/qualify_live.py` — 12/12 PASSED)

All 12 v0.1.0-rc1 live Docker tests passed after Phase 6A integration with zero regressions (`counter: 0 → 16`).
