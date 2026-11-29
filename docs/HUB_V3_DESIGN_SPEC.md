# MIRA Intelligence Hub 3.0 — Final Design Spec (G2 → G3)

**Owner:** Opus 5.5 · **Date:** 2026-11-29 · **Direction:** **A Porcelain** (light) with **Graphite** as the dark scheme, plus the borrowed patterns in `reports/HUB_V3_VISUAL_DIRECTION.md` §3.
**Normative order:** this file > `reports/HUB_V3_VISUAL_DIRECTION.md` (must-fix list) > `docs/HUB_V3_DESIGN_SPEC_DRAFT.md`. The draft's §0.3 (state system and raw→state mapping), §0.6 (shell rules), §0.7 (honesty rules), §A.4–A.7 (page data bindings) and §B.6 (decision timeline) **stay normative** except where changed below.
**Code base:** build on the existing shared layer `frontend/src/v3/` (commit `5f41d13`) and the A prototype (`342c943`). B and C are removed at the end of G3 (WP1).

## 1. Tokens

### 1.1 Scheme selection
- `Appearance › Theme`: **System** (default on fresh install) · **Porcelain (light)** · **Graphite (dark)** · the 8 legacy themes (Midnight, Arctic, Obsidian, Deep Ocean, Nordic, Aurora, Paper, High Contrast), re-tokened onto the names below.
- `<html data-theme="porcelain|graphite|midnight|…">`. The `data-proto` attribute is removed.
- **Migration** (no silent override):
  - New key **`mira.hub.appearance.v2`** (`version: 2`).
  - On first run of v3: if `v2` exists, use it. Otherwise, if `mira.hub.appearance.v1` exists, copy every field. **`theme` is kept exactly as stored**, including `"midnight"`, because v1 cannot tell a default from a choice. Clamp `textScale` into the new range and leave v1 untouched for rollback. If neither exists, use the defaults (`theme: "system"`).
  - When a migrated user's theme is a legacy theme, Settings shows a one-time dismissible note: "A new default look is available: Porcelain / Graphite." It is never applied automatically.
- **Appearance never changes security policy.** No appearance code may import from the API write functions.

### 1.2 Porcelain (light) and Graphite (dark): final values
Porcelain = draft §A.1 values; Graphite = draft §B.1 values (contrast tables in the draft apply). One change:
- `--color-border-control`: Porcelain `#878E99` (3.30:1), Graphite `#6B707B` (3.57:1). Unchanged; confirmed.

Graphite uses **A's type, spacing, radius and layout**, not B's density. Only the colours come from B.

### 1.3 Legacy themes
Map each legacy `ThemeTokens` field (`frontend/src/theme/themes.ts`) to the semantic names:

| Semantic token | Legacy field |
|---|---|
| canvas | bgApp |
| sidebar | bgSidebar |
| surface | bgSurface |
| elevated | bgElevated |
| border | borderSubtle |
| border-control | borderStrong (raise to ≥ 3:1 vs surface where it fails; computed fixes go in `tokens.css` comments) |
| text-1 / text-2 / text-muted | textPrimary / textSecondary / textMuted |
| accent / accent-text | accent / accentContrast |
| hover | bgElevated |
| selected | selectionBg |
| focus | focusRing |
| allow | statusGood |
| hold | statusWarn |
| deny | statusDanger |
| unknown | statusNeutral |
| degraded | statusWarn (shape and icon differ) |
| unsupported | statusNeutral |
| info | accent |

Fix **Nordic `statusDanger`** to ≥ 4.5:1 (currently 4.40). Type, spacing and radius always come from §2–§3, never from a theme.

## 2. Typography (Porcelain scale; all schemes)
- Font: **Be Vietnam Pro** (UI) and **JetBrains Mono** (code, IDs, hosts in tables), bundled locally from `@fontsource/*@5.3.0` (latin + vietnamese, OFL in `frontend/src/v3/fonts/licenses`). **Inter is removed from the bundle** after G3; `--font-system` stays as the fallback.
- Tokens (rem; root = 16 px × textScale):

| Token | Size / line height | Weight |
|---|---|---|
| display | 2 / 2.5 | 600 |
| page-title | 1.5 / 2 | 600 |
| section-title | 1.125 / 1.625 | 600 |
| subsection | 1 / 1.5 | 600 |
| body | 0.9375 / 1.5 | 400 |
| body-small | 0.875 / 1.375 | 400 |
| label | 0.8125 / 1.25 | 500 |
| caption | 0.75 / 1.125 | 400 |
| metric | 1.75 / 2.25 | 600, tabular |
| code | 0.8125 / 1.25 | 400 |

- **textScale range 0.875–1.25**, in steps of 0.05 (Appearance slider and validation). The 125 % layout must pass at 1024 × 768.
- Forbidden: `text-[10px]`, `text-[11px]`, uppercase label styling, letter-spacing above 0.01em on UI text.

## 3. Spacing, radius, motion, elevation
- **Spacing:** 4 · 8 · 12 · 16 · 20 · 24 · 32 · 48 px only.
- **Radius:** controls 6 · panels 10 · dialogs 14 · badges 6.
- **Motion:** hover 140 ms; panel/drawer 200 ms, `cubic-bezier(.2,.8,.2,1)`. Reduced motion (OS or pref) means fade 120 ms only.
- **Elevation:** only drawers, dialogs, menus and the palette use `--shadow-elevated` (Porcelain `0 8px 24px rgb(22 24 29/.12)`; Graphite none, border only).
- **Density pref** (compact / comfortable / spacious) changes **only** row heights and section gaps: list rows 40 / 48 / 56 px; section gap 32 / 48 / 56 px.

## 4. App shell
- **Sidebar:** 232 px (collapsed 64 px; toggle with `aria-expanded`; ⌘\ shortcut). Contents:
  - Mark + "MIRA" + version (from `package.json`).
  - Group headings Workspace / Protection / Intelligence / System, with items 36 px tall.
  - Tooltips carry the C-style one-line descriptions.
  - Footer: connection status, preset select, language toggle EN/VI.
- **Header** (content area, 56 px): breadcrumbs (caption) and page-title row; page actions on the right; **Search ⌘K** button (200 px). The top 40 px is a Tauri drag region (`data-tauri-drag-region`; controls opt out). Keep macOS native decorations.
- **Content width:**
  - **Reading pages** (Overview, Investigation full page, Settings, Onboarding): max 1120 px.
  - **List pages** (Activity, Security Inbox, AI Connections tables, Web & Software catalog, Knowledge search, Diagnostics logs): max 1440 px.
  - Padding 32 / 24 / 16 px at ≥ 1280 / ≥ 1024 / narrow.
  - Below 900 px the sidebar becomes an overlay drawer (focus-trapped).
- **⌘K palette:** search input; results = pages (label + description) + recent hosts (`/api/activity` `canonical_host`) + actions ("Review inbox", "Open approvals"); APG dialog behaviour.
- **Keyboard:** `j/k` list movement, `Enter` open, `Esc` close, `g o` / `g i` / `g a` / `g w`, `?` shortcut sheet.
- **Connection:** `/api/health` poll 15 s. On failure, a shell banner "Cannot reach MIRA Core" (DEGRADED) plus Retry, and all pages show their error state. Never "E5 DEGRADED / KB rev 0".
- **Preset:** default **Personal**, persisted in `mira.hub.v3.preset`. Presentation only.
- **No** time-range or theme selector in the shell.

## 5. Components (WP1 delivers; everyone else consumes)
Barrel `frontend/src/v3/ui/index.ts`. Minimum API:

| Component | Props (essential) | Notes |
|---|---|---|
| `Button` | `variant: primary\|secondary\|ghost\|danger`, `size: sm\|md`, `loading`, `disabled`, `icon` | md height 32 px, sm 28 px; target ≥ 24 px |
| `IconButton` | `label` (required, aria), `icon`, `size` | 28 / 32 px square |
| `Input`, `Select`, `Search`, `Toggle`, `Checkbox` | label required (visible or `aria-label`), `error`, `hint` | border-control token |
| `Tabs` | `items[{id,label,count?}]`, `value`, `onChange` | underline style, arrow-key navigation |
| `Tooltip`, `Menu` | | keyboard accessible |
| `Dialog` | `title`, `onClose`, `initialFocusRef`, `footer` | focus trap, Esc, focus return (existing `useFocusTrap`) |
| `Drawer` | `width: 520\|640`, `title`, `onClose`, `onExpand?` | same a11y |
| `DataTable` | TanStack; `columns`, `rows`, `sticky`, `selectable`, `pageSize`, `onRowOpen`, `emptyState`, responsive `hideBelow` per column | 48 px rows (density) |
| `StatusBadge` | `info: StateInfo`, `label?`, `iconOnly?` | draft §0.3 shapes; exists, keep |
| `EmptyState`, `LoadingState`, `ErrorState` | `title`, `detail`, `action?` | LoadingState = page skeleton in the real layout, not grey bars |
| `PageHeader` | `title`, `description`, `breadcrumbs`, `actions` | |
| `Section` | `title`, `description?`, `actions?` | hairline divider, 48 px gap |
| `DetailList` | `items[{term, value, mono?}]` | |
| `Metric` | `label`, `value`, `unit?`, `source?` | text only, no card |
| `ChartContainer` | `minPoints=6`, `data`, `emptyState` | renders an empty state below `minPoints` (P0-11) |
| `EvidenceItem` | `id`, `onOpen` | links to Knowledge |
| `PolicyDecision` | `request`, `response`, `outcome`, `coverage` | decision badge + outcome text + coverage |
| `DecisionTimeline` | event object | B's 5 steps + optional spans |
| `Toast` | `kind`, `message`, `action?` | non-blocking errors (research R12) |

## 6. Page implementation notes
Data bindings follow draft §A.4–A.7 unless noted. "WPx" = owning work package (`docs/HUB_V3_WORK_PACKAGES.md`).

1. **Overview (WP2).** Draft §A.4, with these changes:
   - Coverage section ends with C's **bulleted "Not covered"** list and the sentence "The Hub has no report from Browser Guard or the MCP Gateway."
   - "Needs attention" sorted DENY > HOLD > other, with the `epistemic_label` first for non-blocked cases.
   - Personal preset: "Recent decisions" as **C-style sentences**. Developer/Admin: compact rows and the "Pipeline" metrics section with `source` captions.
2. **Activity (WP2).** List page:
   - DataTable with columns Time · Host (mono) · Decision (badge) · Outcome (text) · Reason (sentence) · Latency (hidden < 1200 px).
   - Filters decision / direction / category / `q` (the real params), live toggle (SSE as today), sanitized export (existing).
   - Server `limit` 200; client page size 50. Row → Investigation drawer.
3. **Security Inbox (WP2).**
   - Personal: A list (draft §A.5).
   - Developer/Admin: B triage table (draft §B.5 columns, multi-select bulk "Mark resolved").
   - Columns hidden below 1200 px: Outcome, Events.
   - Actions use the real `ReviewStatus` (`resolved`, `rejected` + feedback, `pending-review`).
4. **Investigation (WP2).** Drawer 640 px (from Activity/Inbox/Overview) → "Open full page".
   - Body = header (host, method, time, direction) + `PolicyDecision` + **`DecisionTimeline`** (draft §B.6 centre) + Evidence (`EvidenceItem`s or the empty sentence) + Next step (`safe_resolution`).
   - Raw JSON only in Developer/Admin presets.
5. **Web & Software (WP2).** Two tabs, **Destinations** and **Software**.
   - Destinations (`/api/trust`): host · trust indicator (draft §0.3 trust mapping) · coverage % · last verified · reason (`change_reason` mapped).
   - Software (`/api/software`, search, category filter): name · publisher · category · reviewed URL · authorization badge.
   - Row → **Trust Passport drawer** with sections Identity (canonical ID, publisher, official source, provenance), Trust (score **or** "Unknown", coverage, reason, evidence IDs, knowledge revision), Applicability (if present), and the note "Trust index is a heuristic, not a probability of safety." No raw booleans; "Policy approved: false" becomes "Not approved for automatic use".
6. **AI Connections (WP3).** Draft §A.7 with:
   - Approvals as a DataTable (Admin/Developer) or list (Personal).
   - Dialog copy includes "There is no 'always allow'".
   - **Default empty state** designed (governance is in-memory in the lab dashboard).
   - Tools labelled "Sample data" while the API returns the built-in sample.
   - Tasks show budget **limits only** ("usage not reported").
7. **Policies (WP3).** Sections:
   - **Protection surfaces**: the honest coverage table, the same data as the Overview coverage, plus the static capability text from `PlatformControlPage`.
   - **Simulate**: `/api/simulator/run`, labelled "No network side effects".
8. **Knowledge (WP3).** Tabs:
   - **Graph**: search-first; legend; focused neighbourhood ≤ 35 nodes; evidence inspector; keyboard-accessible list alternative listing the same nodes and edges. Remove the hard-coded `#070d19`; use tokens.
   - **Search**: retrieval modes.
   - **Lab tools**: trust calculator rendered as a `DetailList` instead of JSON, sandbox assess, both labelled "No network".
   - **Sources & packs**: sources, packs, revoke with a confirm dialog, exposures.
   - **Feedback review**: `/api/feedback`, review.
9. **Runtime (WP3).**
   - Models: `/runtime/supervisor`, `/metrics/models` with real model IDs, state, backend, invocations (0 shown as 0).
   - Profile switch (`POST /api/runtime/profile`) with an explanation of Lite / Adaptive / Balanced.
   - Restart core (Tauri only, existing command).
   - Metrics with units and source.
   - **Traces** tab (`/api/traces`, `/api/temporal/graph`).
10. **Diagnostics (WP3).** Logs explorer (`/api/logs`, filters, live, copy JSON) + health details.
11. **Settings (WP3).**
    - **Appearance**: theme cards for all 10 schemes, density, text scale 87.5–125 %, reduced motion, chart patterns, colour-vision palette, language, reset, import/export. The live preview uses **real components** with the label "Sample data" (P0-11).
    - **Workspace preset.**
    - **Enterprise pilot**: read-only `/api/enterprise/overview` with the label "Pilot-qualified library; not enforced in the proxy hot path".
    - **About**: version, licences, fonts.
12. **Onboarding (WP3).** First run when `mira.hub.v3.onboarded` is absent. Three steps:
    1. "What MIRA covers": coverage plus not covered.
    2. "Proxy & certificate": explicit proxy and user-installed CA; shows `ca-guide` commands. **Nothing is installed**; consent text as is.
    3. "Choose your look and language".

    Lite requires no model download. The flow can be skipped, and can be reopened from Settings.
13. **Browser extension (WP3).** `extension/popup.html`, `options.html`, `src/popup.ts`, new `src/options.ts`.
    - Porcelain/Graphite tokens via `prefers-color-scheme`, Be Vietnam Pro bundled in the extension.
    - Popup sections:
      - **Connection**: "Connected to MIRA Desktop" only when the native host responds; otherwise "Not connected; assessment unavailable" (P0-12).
      - **This site**: origin; **Assessment** (trust status label, never "Trust Index" without "heuristic"); **Enforcement** (whether a DNR rule applies, if reported, otherwise "Not reported").
      - "Open MIRA" uses the desktop-reported URL when available, otherwise says so; no hard-coded lab port.
    - The options select must actually save to `chrome.storage` (currently inert) **without changing permissions**: profile is a preference only.
    - **MV3 permissions unchanged.**

## 7. Cross-cutting acceptance (all WPs)
- Every control calls an existing endpoint or command. No fabricated data; sample data is labelled.
- EN + VI strings for everything (`frontend/src/v3/i18n/*`); no hard-coded English in TSX.
- WCAG 2.2 AA intent: focus visible, dialogs per APG, targets ≥ 24 px, labelled controls, state never colour-only, reduced motion respected. Automated axe runs are evidence, not proof.
- Screens verified at 1440 × 900, 1280 × 800, 1024 × 768 and 390 px wide; EN and VI; Porcelain and Graphite; 100 % and 125 %.
- No backend, CSP or Tauri capability change, **except** the P0-5 fix (WP1-X), which happens only after orchestrator and independent security approval.
