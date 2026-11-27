# MIRA Intelligence Hub 2.1 — Design Research Synthesis

**References Studied:**
- Grafana Dashboard Best Practices (visual hierarchy, row grouping, consistent thresholds, time-range & variable synchronization)
- Datadog Log Explorer & Trace Explorer (faceted filtering, compact monospace rows, correlated trace-to-log drill-down, flame/waterfall spans)
- Elastic Security UI & Timeline (3-pane investigation canvas, draggable/clickable evidence pinning, entity-centric context)
- Cloudflare Security Events (plain-language action summaries vs raw rule IDs, explicit "stopped/challenged" vs "confirmed attack" framing)
- Microsoft Defender XDR Incident Cases (evidence story, entity graph, recommended actions, role-appropriate progressive disclosure)
- Carbon Design System Themes (semantic token layering: background, layer-01/02, border-subtle, text-primary/secondary, support-status, interactive-focus)
- Nielsen Norman Group Progressive Disclosure (3-level hierarchy: primary status/actions -> operational trends -> deep diagnostics)
- WCAG 2.2 AA (4.5:1 normal text contrast, 3:1 large text & UI/non-text contrast, visible 2px+ focus rings, reduced motion, forced-colors, non-color status/chart patterns)

## Extracted Interaction Patterns for MIRA Hub 2.1

1. **Semantic Theme Token Contract (Carbon + Grafana):** Components bind strictly to semantic CSS custom properties (`--bg-app`, `--bg-sidebar`, `--bg-surface`, `--bg-elevated`, `--text-primary`, `--text-secondary`, `--text-muted`, `--accent`, `--status-*`, `--chart-*`, `--graph-*`) rather than Tailwind palette classes (`text-teal-400`, `#14b8a6`), enabling 8 validated themes + System mode with zero component duplication.
2. **3-Level Progressive Disclosure Overview (NN/g + Cloudflare + Defender):**
   - Level 1: Protection Coverage, Important Findings, Recommended Actions, Runtime Availability (with explicit boundary: explicit proxy traffic only, denied != confirmed malware).
   - Level 2: Traffic Trends, Policy Decision Distribution, Recent Trust Changes, Software Exposure, Agent Governance Summary.
   - Level 3: Technical Diagnostics, Runtime Metrics, Detailed Security Evidence (collapsible/expandable for Developer & Research presets).
3. **Unified 3-Pane Investigation Workspace (Elastic Timeline + Datadog Trace Explorer):**
   - Left: Filtered related events (`?event=` / `?flow=` / `?host=`).
   - Center: Decision explanation, timeline, and interactive Request Trace Waterfall.
   - Right: Evidence IDs, Trust Passport, Knowledge Graph expansion, Policy & Signed Receipt inspection.
   - URL-synchronized deep links + browser Back/Forward history.
4. **Customizable Layout Presets (Grafana + Defender):**
   - 4 presentation presets (*Personal Essential*, *Developer Observability*, *Administrator Security Operations*, *Intelligence Research*) decoupled from backend RBAC/authorization, with widget reorder (keyboard + pointer), resize, hide/restore, column picker, and local persistence.
