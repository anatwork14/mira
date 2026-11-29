# MIRA Intelligence Hub 2.1 — User Experience & Workspace Presets

## 1. Four Presentation Presets

Presets control presentation density, default landing time range, navigation prioritization, and default widget visibility — they **do not** alter backend RBAC or authorization:

1. **Personal Essential (`personal`):** Plain-language protection status, policy boundary clarity, default `24h` window, Level 3 technical diagnostics collapsed by default.
2. **Developer Observability (`developer`):** Fast-path vs smart-path telemetry, time-series cadence, latency p50/p95, traces, logs, and diagnostics expanded by default (`1h` window).
3. **Administrator Security Operations (`admin`):** Agent governance, Security Inbox summary, policy distribution, and enforcement metrics (`24h` window).
4. **Intelligence Research (`research`):** Knowledge revision, E5 embedding coverage, retrieval modes, and diagnostics expanded (`7d` window).

## 2. Workspace Customization & Connected Investigation

- **Overview Customization (`OverviewPage.tsx`):** Keyboard-accessible Up/Down widget reordering, Half/Full width toggle, Show/Hide for optional widgets (mandatory `kpis` banner cannot be hidden), local persistence (`mira.hub.layout.v1`), and `Restore Default Layout`.
- **Connected Investigation (`InvestigationPage.tsx`):** 3-pane collapsible workspace (Related Events -> Decision Explanation & Trace Waterfall -> Evidence & Provenance + Knowledge Graph jump) with URL hash synchronization and browser Back/Forward support.
- **Appearance Studio (`AppearanceStudioPage.tsx`):** Live theme gallery, accent overrides, density, text scaling, sidebar collapse, reduced motion, chart patterns, color-vision palette, EN/VI localization, and validated JSON import/export.
