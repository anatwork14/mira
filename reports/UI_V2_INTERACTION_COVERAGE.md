# MIRA Intelligence Hub 2.0 — Interaction Coverage Report

**Candidate:** `v0.8.0-beta.3`  
**Verification Sources:** `frontend/e2e/qa_hub_v2.mjs`, `tests/test_hub_v2.py`, `frontend/src/App.test.tsx`

## 1. Interactive Controls Verified

| Area | Controls & Journeys Tested | Method | Status |
| --- | --- | --- | --- |
| Global Shell | Experience mode selector (`personal`, `developer`, `admin`), Time range selector (`15m`..`30d`), Dark/Light theme toggle, Command Palette (`Control+k` open, `Escape` close), Mobile nav drawer toggle (`390x844`) | Playwright | PASS |
| Overview | `Inspect Live Activity` CTA, `Open Security Inbox` CTA, ECharts time series & distribution charts | Playwright | PASS |
| Live Activity | Flow table population, row click -> Event Detail Drawer (`role="dialog"`), `Inspect Request Trace` handoff -> Temporal & Traces | Playwright | PASS |
| Temporal & Traces | End-to-End Request Trace Waterfall rendering and span inspection | Playwright + pytest | PASS |
| Knowledge Graph | Cytoscape bounded graph load (`max 35 nodes`), node/edge inspector panel | Playwright + pytest | PASS |
| Trust & Software | Catalog search input (`python`), table filtering | Playwright | PASS |
| Logs & AI Metrics | Structured Log Explorer, Qwen & E5 model telemetry, 6-mode retrieval metrics | Playwright + pytest | PASS |
| Lab & Inbox | Retrieval Playground (`adaptive` 7th mode -> `requested=adaptive`), `Evaluate Synthetic`, `Run Non-Mutating Sim` | Playwright + pytest | PASS |
| Agents & Admin | Mode switch to `admin`, governance & task list, unauthorized mutation rejection (`401`) | Playwright + pytest | PASS |

## 2. Defect Found & Fixed During Interaction QA

- **Issue:** Pressing `Escape` while the Command Palette (`⌘K`) was open did not dismiss the modal overlay, causing the backdrop to intercept subsequent pointer events.
- **Fix:** Added `Escape` key handling in `frontend/src/App.tsx` (`setCmdOpen(false); setMobileNavOpen(false);`) and added `role="dialog" aria-modal="true" aria-label="Command palette"`. Rebuilt bundle and re-verified with Playwright (`PASS`).
