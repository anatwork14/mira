# MIRA Intelligence Hub 2.0 (v0.8.0-beta.3) — Baseline Critique (UX00)

**Inspected Baseline:** `http://127.0.0.1:8088` (`v0.8.0-beta.3`, commit `5b6f8b3`), `frontend/src/*`, and `reports/screenshots/01..11`.

## 1. Inventory of Current CSS Variables & Hardcoded Colors

- **CSS Variables (`frontend/src/index.css`):** Only 7 tokens (`--bg-primary`, `--bg-card`, `--bg-elevated`, `--text-primary`, `--text-muted`, `--border-subtle`, `--accent-teal`) supporting only 2 themes (`root` light, `html.dark`).
- **Hardcoded Colors Found Across `frontend/src/`:**
  - `App.tsx`: `text-teal-500`, `bg-teal-500/15 text-teal-400`, `bg-black/20`, `bg-black/50`.
  - `DesignSystem.tsx`: `border-emerald-500/30`, `bg-emerald-500/15 text-emerald-400`, `amber-500`, `rose-500`, `slate-500`.
  - `OverviewPage.tsx`, `LabInboxPage.tsx`, `DevOpsLogsPage.tsx`, `ActivityPage.tsx`: hardcoded `#94a3b8`, `#14b8a6`, `#10b981`, `#f59e0b`, `bg-teal-600 text-white`, `bg-black/30`.
  - `KnowledgeGraphPage.tsx`: hardcoded Cytoscape hex colors (`#0d9488`, `#e2e8f0`, `#6366f1`, `#10b981`).

## 2. Prioritized Design & UX Critique

1. **P0 — Hardcoded Colors Break Multi-Theme Consistency:** ECharts labels (`#94a3b8`) and Cytoscape nodes/labels (`#e2e8f0`) do not adapt when switching themes, reducing contrast on light backgrounds.
2. **P0 — ECharts Dependency (`5.6.0`):** Carries `GHSA-fgmj-fm8m-jvvx` (Moderate XSS); upgrade to `6.1.0` and centralize chart adapters.
3. **P1 — Disconnected Investigation Context:** Inspecting an event in Live Activity opens a drawer, then jumps to Temporal & Traces without preserving the side-by-side related events list or evidence/policy inspector in one unified canvas with browser Back/Forward deep links.
4. **P1 — Flat Overview Hierarchy & Non-Customizable Layout:** All 8 KPI cards and charts render at equal visual weight in all modes; users cannot reorder/resize/hide optional widgets, save layouts, or switch density/text scaling.
5. **P1 — Limited Theme & Accessibility Controls:** Only Dark/Light toggle exists; no System mode, no high-contrast theme, no chart accessibility decal patterns, no English/Vietnamese localization, and no Appearance Studio.
6. **P2 — Knowledge Graph Label Overlap (`06_knowledge_graph.png`):** Long `url:https://...` labels overlap adjacent edge labels in dense clusters; needs concise label truncation + full URI in inspector.
