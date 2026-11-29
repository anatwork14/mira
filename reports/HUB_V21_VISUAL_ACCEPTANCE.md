# MIRA Intelligence Hub 2.1 — Visual & Browser Acceptance Report (UX14)

**Candidate:** `v0.8.0-beta.4` (branch `feat/mira-intelligence-hub-v21`)  
**Target:** Live Docker Compose dashboard (`http://127.0.0.1:8088`)  
**Script:** `frontend/e2e/qa_hub_v21.mjs`  
**Screenshots Directory:** `/Users/teobun/Desktop/workspace/projects/mira/reports/screenshots/v21`  
**Result:** **PASS** (`errors: []`, 0 console errors, 0 uncaught page errors)

## 1. Theme Gallery & Workspace Coverage

- **8 Built-in Themes Captured:** `theme_01_midnight.png`, `theme_02_arctic.png`, `theme_03_obsidian.png`, `theme_04_deep-ocean.png`, `theme_05_nordic.png`, `theme_06_aurora.png`, `theme_07_paper.png`, `theme_08_high-contrast.png`.
- **Key Workspaces Captured:** `v21_appearance_studio.png` (Vietnamese localization + theme gallery + live preview), `v21_investigation.png` (3-pane Investigation Workspace), `v21_graph_aurora.png` (Cytoscape Knowledge Graph in Aurora theme), `v21_mobile_390x844.png` (390px mobile drawer).
- **Persistence & Reload:** `high-contrast` persisted across full `page.reload()` via `localStorage` (`mira.hub.appearance.v1`) with pre-hydration anti-flash script.
- **Responsive Reflow:** `horizontal_overflow: false` across `1280x800`, `1920x1080`, `768x1024`, and `390x844`.

## 2. Visual Defects Found & Fixed During Inspection

1. `OverviewPage.tsx` displayed `DB NaN KB` when `telemetry_db_bytes` was absent; fixed fallback to `(m.telemetry_db_bytes ?? m.db_size_bytes) || 0`.
2. `LabInboxPage.tsx` Retrieval Playground hit header caused minor horizontal overflow at `390x844`; fixed with `flex-wrap gap-1 break-all`.
3. `InvestigationPage.tsx` requested `/api/traces/{id}` before checking recorded trace IDs, logging a browser `404`; fixed by gating `traceDetail` on `traceIds.has(selectedId)`.
