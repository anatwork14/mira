# MIRA Intelligence Hub 2.1 — Semantic Design System

**Source of Truth:** `frontend/src/theme/themes.ts`, `frontend/src/theme/ThemeContext.tsx`, `frontend/src/index.css`, `frontend/src/components/DesignSystem.tsx`

## 1. Semantic Token Contract

All UI components, ECharts visualizations, and Cytoscape graph styles consume a single semantic token contract rather than component-specific theme branches:

- **Surfaces:** `--bg-app`, `--bg-sidebar`, `--bg-surface`, `--bg-elevated`
- **Borders:** `--border-subtle`, `--border-strong`
- **Typography:** `--text-primary`, `--text-secondary`, `--text-muted`
- **Interactive & Focus:** `--accent`, `--accent-hover`, `--accent-contrast`, `--selection-bg`, `--focus-ring`, `--disabled-bg`, `--disabled-text`, `--input-bg`, `--input-border`, `--tooltip-bg`, `--tooltip-text`
- **Status:** `--status-good` / `--status-good-bg`, `--status-warn` / `--status-warn-bg`, `--status-danger` / `--status-danger-bg`, `--status-neutral` / `--status-neutral-bg`
- **Density:** `--card-pad` and `--section-gap` driven by `data-density="compact" | "comfortable" | "spacious"`
- **Data Visualizations:** `chartSeries[0..5]`, `chartGrid`, `chartAxis`, plus Cytoscape `graphNodeProduct`, `graphNodePublisher`, `graphNodeUrl`, `graphNodeEvidence`, `graphEdge`

## 2. Shared Visualization Adapters

- `EChartBox` (`frontend/src/components/DesignSystem.tsx`): Injects theme series/axis/grid/tooltip tokens, supports `aria.decal.show` accessibility patterns, supports Okabe-Ito color-vision-friendly categorical palette, and cleanly disposes ECharts instances on unmount.
- `KnowledgeGraphPage`: Updates `cy.style(...)` reactively on theme changes without destroying zoom, pan, or selection.
