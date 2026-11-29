# UI00 — MIRA Intelligence Hub: Baseline Design Audit

**Author:** Opus 5.5 (Principal Product Designer / independent reviewer) · **Date:** 2026-11-29
**Codebase:** worktree `mira-wt-hub-v3`, branch `feat/mira-intelligence-hub-v3` @ `4bdd2a9`, read only (no CSS or code edits).

## What this audit is based on
- **Source:** every file in `frontend/src` (3,937 lines), `extension/` (popup, options, manifest, `src/*.ts`), `desktop/src-tauri/` (`main.rs`, `tauri.conf.json`), and the relevant backend routes in `mira/dashboard/app.py`.
- **Real rendered app:**
  - Hub screenshots already in the repo: `reports/screenshots/01–11*.png` and `reports/screenshots/v21/*.png`, captured from the live Docker dashboard.
  - About 60 frames of the live Hub that Opus inspected on 2026-11-28 during the video review: Overview, Live Activity, Investigation, Trust & Software, Knowledge Graph, Logs & AI Metrics, Traces, Lab & Inbox, Agents & Admin, Platform & Surfaces. Web build on Docker lab data.
- **Pending:** Sonnet's new baseline captures (`reports/hub_v3/baseline/`) did not exist when this was written. The **native Tauri window has not yet been viewed by Opus**; findings marked **[verify-native]** must be confirmed on the installed app. This audit will get an addendum once the baselines land.

Severity scale: **P0** misleading, broken, or a security-presentation risk · **P1** major usability or hierarchy problem · **P2** polish or consistency.

## 1. Verdict
The maintainer was right to reject the current UI. The problems go beyond surface styling:
1. The information architecture follows the engineering milestone structure, not user tasks.
2. Several screens **misrepresent real data** because of field-mapping bugs.
3. Vietnamese mode is mostly English.
4. The visual language is a generic dark admin template: navy and teal, bordered cards everywhere, 11–12 px type, uppercase labels, pill-badge spam.

The underlying assets are sound and should be kept: a CSS-variable token layer (`ThemeContext.tsx`), 8 themes, persisted and validated appearance prefs, a hash-based router, lazy pages, ECharts with ARIA and decals, Cytoscape, TanStack Table, and lucide icons.

## 2. P0 findings (fix as part of v3; none needs a backend change)

| # | Finding | Evidence | Impact |
|---|---|---|---|
| P0-1 | **Investigation shows every event as UNKNOWN with "No explicit block reason recorded", even for blocked requests.** | `pages/InvestigationPage.tsx:135,165,170,224` read `ev.decision` / `ev.reason`, but the activity data carries `request_decision`, `response_decision` and `reason_codes` (`pages/ActivityPage.tsx:115,129` uses the correct fields). Frame: `reports/screenshots/v21/v21_investigation.png`. | The core "explain the decision" screen says the opposite of the truth. |
| P0-2 | **The Protection Center "Unified Surface Event Feed" shows UNKNOWN for proxy events.** | `pages/PlatformControlPage.tsx:193` uses `ev.final_action \|\| ev.decision`. Seen in the live frames (blocked.target.local shown as UNKNOWN). | Same class as P0-1. |
| P0-3 | **No approval-decision UI exists.** The Hub only counts "Pending Approvals". | `api.ts:66` has only `governanceApprovals()` (list). The backend has `POST /api/governance/approvals/{id}/decide` (`mira/dashboard/app.py:730`) and the governance report describes an "Approval Inbox". The UI shows only a count (`PlatformControlPage.tsx:126`). | The brief's "Approval flow" screen has no implementation. v3 must build it on the existing endpoint, with approve-once only (no "allow always"; `reports/HUMAN_APPROVAL_QUALIFICATION.md`). |
| P0-4 | **Tool Trust Passports are fetched but never shown** (count only). | `PlatformControlPage.tsx:30,126`; `/api/governance/tool-passports` returns 10 dimensions (`reports/MCP_TOOL_TRUST_PASSPORT.md`). | The AI Connections story is invisible. |
| P0-5 | **[verify-native] The Tauri CSP probably blocks most API calls.** | `tauri.conf.json` CSP `connect-src 'self' ipc: http://ipc.localhost`, while `api.ts:29-33` sends every other `/api/*` to `http://127.0.0.1:<core_port>` via `fetch`. Only health, software and trust-calc go over IPC. | If confirmed, most native pages are empty or erroring. Sonnet must confirm on the installed app. A fix would touch the CSP or IPC routing and so **needs a security review** per the brief. |
| P0-6 | **Overview headline "Protection Active — N policy actions enforced" reads as a general "you are safe".** | `OverviewPage.tsx:246`. The coverage caveat sits in small grey text below it. | The brief forbids a universal "safe" message. v3 must lead with coverage (what is protected and what is not), not reassurance. |
| P0-7 | **The browser extension popup cannot tell assessment from enforcement** and opens a hard-coded `http://127.0.0.1:8088` (the Docker lab port, not the desktop core's dynamic port). | `extension/popup.html` rows "Trust Status / Trust Index / Evidence Coverage"; `extension/src/popup.ts:34`. | The user can't tell whether a site was blocked or only rated. |

## 3. P1 findings

**Information architecture and navigation**
- **IA-1:** the 11 nav items follow engineering names ("Platform & Surfaces", "Lab & Inbox", "Temporal & Traces", "Logs & AI Metrics"). The **Security Inbox is hidden inside "Lab & Inbox"**, next to a Retrieval Playground and a Policy Flight Simulator, and reviewing cases is a primary task. AI governance is split across "Agents & Admin" and "Platform & Surfaces".
- **IA-2:** groups exist in code (`App.tsx:40`, group monitor/investigate/intelligence/govern) and have i18n keys (`nav.group.*`), but **the sidebar renders a flat list** with no group headings.
- **IA-3:** **the default workspace is "Developer Observability"** (`App.tsx:66`), not Personal, so first-run users get latency KPIs and diagnostics. The preset is **not persisted**, so a reload resets it. This contradicts the brief ("default Personal workspace not flooded").
- **IA-4:** **internal ticket IDs are visible in headings**: "(B13)", "(C10–C14)", "(UI08)", "(UI09)", "(UI10)", "(UI11)", "(UI12)", "(UI13)", "(UI15 / UI16)". Files: `PlatformControlPage.tsx:58,105`, `TemporalTracePage.tsx:48,122`, `DevOpsLogsPage.tsx:61,69`, `LabInboxPage.tsx:57,59,133`, `AgentsAdminPage.tsx:51`.
- **IA-5:** the app identity is inconsistent: "MIRA Hub 2.1 · v0.8.0-beta.4" (`i18n/translations.ts:5-6`), window title "MIRA Desktop — Security Intelligence Hub" (`tauri.conf.json`), package `0.8.0-beta.3`, extension "v0.9.0". The brand mark is a generic `Cpu` icon (`App.tsx:121`).
- **IA-6:** task revocation asks the user to paste an **admin token into a text field** on the Agents page (`AgentsAdminPage.tsx:59,94`). This needs a deliberate, clearly scoped admin interaction design (presentation only; auth semantics unchanged).

**Hierarchy and layout**
- **HL-1:** "card soup". Overview has 11 `MetricCard`s plus 3 chart cards and a category chip row (`OverviewPage.tsx`; `02_overview_light_personal.png`). Every block has the same weight: a bordered `rounded-xl` box with a coloured border by tone (`DesignSystem.tsx:17-30`). Nothing leads.
- **HL-2:** **every page invents its own header.** Some use `h2` in a card, some `h3`, and Investigation uses a span (`InvestigationPage.tsx:93`). There is no shared PageHeader (title, description, primary action), no breadcrumbs.
- **HL-3:** **the header crowds global controls**: three `<select>`s (preset, time range, theme) plus Appearance (`App.tsx:182-229`). Theme is an appearance setting and does not belong in the global toolbar. The **time range applies only to Overview** but sits in global chrome.
- **HL-4:** the sidebar footer shows "E5 Status READY · KB rev 329" (`App.tsx:152-158`), developer jargon on every page for every persona.
- **HL-5:** charts are decorative more than informative. The 1-hour time series is a smooth spline over 3 points (`02_overview…png`), the donut is a single dominant colour, and the "Top destinations" bar chart has three bars. The Appearance "Live Theme Preview" chart is **an empty axis grid** (`v21_appearance_studio.png`).
- **HL-6:** Investigation's 3-pane layout is the right idea, but the list items repeat "target.local · GET · UNKNOWN" with no differentiation, and the centre pane is mostly an empty-state box.

**Typography**
- **TY-1:** **the font is declared, not shipped.** `index.css:57` says `font-family: Inter, -apple-system…`, but there are no `@font-face` rules or bundled files, so the app renders in whatever the OS falls back to (San Francisco on macOS, Segoe on Windows). There are no Vietnamese-specific font checks.
- **TY-2:** **the type is too small**: 100 uses of `text-xs` (12 px) and 28 of `text-[10px]/[11px]` across pages and shell. Nav labels are 12 px, sidebar status 11 px, the table reason-code column 11 px mono, and `kbd` 10 px. There is no type scale or semantic tokens.
- **TY-3:** **text scale is capped at 0.9–1.2** (`theme/themes.ts:453`), so the brief's 125 % test cannot be selected. Scaling is applied as root `font-size` (good), but the many px-based arbitrary sizes do not scale with it.
- **TY-4:** uppercase plus wide tracking on every metric label (`DesignSystem.tsx:32`); raw enum values shown as text (`DELIVERED_TO_CLIENT`, `BLOCKED_BEFORE_UPSTREAM`, `HIGHER_OBSERVED_TRUST`) in badges and tables.

**Color and status semantics**
- **CO-1:** **status and brand share hues.** "Good" green (`#34d399`) and accent teal (`#14b8a6`) are close, so selected nav items, primary buttons and ALLOW all read alike. Metric cards use the status colours for *borders* as decoration (`tone`).
- **CO-2:** **one badge component maps about 25 raw values to only 4 colours** (`DesignSystem.tsx:39-82`). REVOKED, HIGH_CONCERN, FAILED and DENY all look identical. HOLD/WARN looks identical to DEGRADED, and UNKNOWN identical to UNSUPPORTED/INFO. The security states the brief requires (ALLOW/HOLD/DENY/UNKNOWN/DEGRADED/UNSUPPORTED/INFO) are not modelled. The good part: an icon plus text accompanies colour, so it is not colour-only.
- **CO-3:** the 8 themes are full token sets (good), but they encode only surface and status. There are no tokens for hover, selected, disabled-text-on-surface, or chart roles per security state. The extension popup hard-codes its own hex palette (`popup.html` `<style>`).

**Components and interaction**
- **CP-1:** **only 7 shared components** (`MetricCard`, `StatusBadge`, `EmptyState`, `ErrorBanner`, `LoadingSkeleton`, `DetailDrawer`, `EChartBox`). Every page re-implements buttons, inputs, selects, tables, tabs and panels with inline Tailwind strings, which means inconsistent padding, radius and focus treatment.
- **CP-2:** **dialogs are not fully accessible.** The command palette (`App.tsx:289-309`) and `DetailDrawer` have `role="dialog"` and `aria-modal`, but **no focus trap, no initial focus and no focus return** (the WAI-ARIA APG dialog pattern requires these). The command palette has **no search input**, which makes it only a list.
- **CP-3:** native `<select>` everywhere, with mixed styling. Drawer backdrop uses `backdrop-blur` (a glass effect the brief says to avoid).
- **CP-4:** loading is a set of generic grey bars. The live frames showed a **skeleton-only Overview** while data loaded, and a Knowledge Graph that is blank for about 1 s.

**Localization (VI)**
- **L10N-1:** **the i18n dictionary has about 33 keys and covers only the shell and nav** (`i18n/translations.ts`). **9 of 11 pages make zero `t()` calls**. Time-range options are hard-coded English ("Last 1h", `App.tsx:203-207`), as are "Text Scaling", "Density", "Collapse sidebar" and similar (`v21_appearance_studio.png`). In Vietnamese mode the user gets mixed EN/VI on every screen.

**Desktop shell (Tauri)**
- **DS-1:** there is no native shell design: a default decorated window titled "MIRA Desktop — Security Intelligence Hub", and the web header is reused as-is. No collapsible-sidebar control in the chrome (only an Appearance checkbox), no breadcrumbs, no connection-status area. **[verify-native]** traffic-light overlap and drag regions are unknown until the installed app is viewed.

**Browser extension**
- **EX-1:** a 340 px dark-only popup with a hard-coded palette, a "Trust Index" label that suggests a calibrated score, and "Open MIRA Desktop / Hub" pointing at the lab port (P0-7). The options page has not yet been inspected visually.

## 4. P2 findings (polish)
- Mixed radii: `rounded-lg` on controls, `rounded-xl` on cards, `rounded-full` on badges.
- Heavy borders on everything, and shadows on metric cards.
- The hover colour is the same as the elevated surface.
- Icon sizes are inconsistent (3.5 / 4 / 6 / 8).
- Monospace is used for host names in lists, which hurts scanning.
- Tables have no sticky headers and long reason codes are not truncated.
- The mobile nav uses a two-column button grid.
- The Inbox shows rows like "UNKNOWN (x)" when the case title is missing (`LabInboxPage.tsx:144-151`; live frames).

## 5. What already works (keep)
- Token architecture: CSS variables are set from TS theme objects (`ThemeContext.tsx:54-103`); prefs are validated on import, with an 8 KB cap (`:113-125`).
- Honest copy already exists, but is buried: `overview.boundary` ("explicit HTTP/HTTPS proxy traffic only…"), the Platform card "Root CA auto-install … disabled by policy", the Trust page "never approved or safe by default".
- Reduced motion (OS and in-app), `forced-colors`, focus-visible outline, ARIA on charts with decal patterns, a colour-vision palette, and `aria-current` on nav.
- Real working actions: Activity live toggle and sanitized export; Inbox Acknowledge / Report FP; task revoke; runtime profile switch; pack revoke; retrieval; trust-calc; sandbox assess; policy simulator; graph search.

## 6. Constraints carried into v3
- **No new capability.** Approval and Passport UIs bind to existing endpoints only (P0-3/P0-4).
- P0-1/P0-2 are frontend field-mapping fixes.
- P0-5 requires a documented change plus an independent security review.
- **Every page must remain reachable** after the IA change; presets stay presentation-only.
- Appearance must never touch policy; the existing `mira.hub.appearance.v1` prefs must migrate without overriding explicit user choices.

## 7. Open items for the addendum
1. View Sonnet's baselines: native window, light/dark, EN/VI, 1440/1280/1024/narrow, 100/125 %.
2. Confirm or refute P0-5 on the installed app.
3. Inspect the extension options page and the side panel.
4. Measure real contrast ratios per theme; this audit has not measured contrast.

---

# Addendum A: what Opus actually saw in Sonnet's baselines (2026-11-29)

## A.0 Images viewed
Opus opened these exact files from `reports/hub_v3/baseline/` with the Read tool. Each was viewed as one of four tiles in a 1920×1080 contact sheet (each tile 960×540, cropped to the top 16:9 of the page), so fine text was read at about 0.67× scale.
- `pages/1440x900/`: overview, activity, investigation, trust, graph, lab, admin, platform, logs, traces, appearance (11)
- `presets/overview_personal.png`
- `locale_vi/`: overview, activity, investigation, platform
- `native_firstrun/`: overview, activity, graph, platform
- `states/`: `loading/overview`, `error_api_down/overview`, `error_http500/activity`, `empty/activity_no_match`
- `textscale_125/`: `1440x900/overview`, `1440x900/investigation`, `1024x768/overview`, `pref_1.25_clamped_appearance`
- `interactions/`: `investigation_event_deny`, `command_palette`, `trust_row_click`, `lab_acknowledge_clicked`
- `themes/`: `arctic/overview`, `paper/overview`, `high-contrast/overview`, `system_light/investigation`
- `extension/`: `popup_real_extension`, `popup_with_http_origin_tab`, `options_real_extension`, `popup_narrow_320`

**Not viewed:** the remaining 1280/1024/390 page sizes, other themes, other interactions, and other loading/error pages. **Native window chrome was not captured** (Screen Recording was not granted), so DS-1 stays unverified.

## A.1 New P0 findings from the baselines (confirmed against source and the live API)

| # | Finding | Evidence |
|---|---|---|
| P0-8 | **Security Inbox actions are broken.** *Acknowledge* and *Report FP* fail with HTTP 422. | `interactions/lab_acknowledge_clicked.png` console (index.json): `422 … Input should be 'pending-review', 'resolved', 'rejected' or 'unknown'`. Frontend sends `"ACKNOWLEDGED"` / `"DISMISSED"` (`pages/LabInboxPage.tsx:154,164`); backend `InboxReviewRequest.status: ReviewStatus` (`mira/dashboard/app.py:38-39`). Report FP calls `submitFeedback` first, then the failing review call. |
| P0-9 | **"Observed Flows 0" beside "Allowed 250".** | `pages/1440x900/overview.png`, `themes/*/overview.png`. Frontend reads `m.total_flows` (`OverviewPage.tsx:153`); `/api/overview` returns `metrics.observed_flows` (live GET on the lab, 2026-11-29). Same class as P0-1. |
| P0-10 | **Inbox cases render as "UNKNOWN (x)".** | `pages/1440x900/lab.png`. The UI reads `c.severity` and a title; a real case has `destination_scope`, `findings`, `execution_outcomes`, `trust_context`, `epistemic_label`, `review_status`, `safe_next_step` (live `/api/inbox`). The useful content exists and is simply not shown. |
| P0-11 | **Fabricated-looking charts.** (a) On native first run with **zero** events, the "Policy Decision Distribution" donut still draws three coloured segments (`native_firstrun/overview.png`). (b) Appearance "Live Theme Preview" plots hard-coded values `[42,48,45,52,58]` / `[3,2,4,2,1]` / `[5,7,4,6,4]` with ALLOW/WARN/DENY badges and no "sample data" label (`pages/1440x900/appearance.png`; `AppearanceStudioPage.tsx:18-23`). | Violates "no invented metrics". In v3, sample previews must be labelled as samples, and zero-data charts must not render. |
| P0-12 | **The extension popup shows "Connected" next to "Trust Status UNSUPPORTED"** with no native host installed. The origin label is unspaced ("Originchrome-extension://…") and the long origin wraps under the label. | `extension/popup_real_extension.png`, `popup_narrow_320.png`. The options page select is inert (Sonnet's note; `options_real_extension.png` shows a lone select on a near-empty page). |

Confirmed again in the images: **P0-1** (`investigation.png`, `interactions/investigation_event_deny.png`: every row UNKNOWN; centre pane "No explicit block reason recorded"), **P0-2** (`platform.png`, `locale_vi/platform.png`: the feed is all UNKNOWN), and **P0-6** (`presets/overview_personal.png`: "Protection Active — 32 policy actions enforced"). The **Developer** preset headline is "Pipeline Telemetry — Fast Path (200) vs Smart Path (0) · p50 1.25 ms" (`overview.png`), developer jargon shown on the default landing page.

**P0-5 (Tauri CSP) is still unverified.** The `native_firstrun` set was captured through Playwright against the native core sidecar, so it ran **outside** the Tauri webview and does not exercise the Tauri CSP. It proves the core serves data, not that the native window can fetch it.

## A.2 Observations by area (seen)
- **Hierarchy.** At 1440×900 the fold shows a hero block plus 4 bordered KPI cards plus the top of a chart. The 4 KPI cards use 4 different border colours (teal, teal, amber, rose), so status hues are used as decoration. Every page has a card-in-card structure, for example Platform's sections inside cards inside the page card.
- **Density and length.** Activity shows 150 rows on one 6,625 px page (index.json `scrollHeight`) with no pagination. Every row carries 2–3 pills (`ALLOW`, `DELIVERED_TO_CLIENT`), and reason codes appear in 11 px mono. The pills dominate and the host name, the useful part, is plain and small.
- **Investigation.** The list repeats "target.local · GET · UNKNOWN" eight times, with no way to tell rows apart except latency. The centre empty state ("No detailed span trace stored") takes most of the pane.
- **Lab.** "Trust Calculator" prints raw JSON (`"trust_score": null, …`) into the page (`interactions/lab_acknowledge_clicked.png`).
- **Trust Passport drawer** (`interactions/trust_row_click.png`): seven key/value lines (`Policy Approved: false`, `Provenance: reviewed-bootstrap`) beside a blurred backdrop. Raw booleans; no explanation of UNKNOWN; most of the drawer is empty.
- **Command palette** (`interactions/command_palette.png`): a static list with no search field, floating mid-screen over the dimmed page.
- **States.** Loading shows six full-width grey bars with no structure (`states/loading/overview.png`). API down shows only "Failed to fetch" + Retry, while the sidebar reads "E5 Status DEGRADED · KB rev 0", which suggests a degraded engine when the engine is unreachable (`states/error_api_down/overview.png`). HTTP 500 shows the raw body `500 Internal Server Error: {"detail":"simulated"}` above a contradictory "No matching events" empty state (`states/error_http500/activity.png`).
- **Vietnamese** (`locale_vi/*`): only the nav, the "Jump" button, the preset name and one Overview sentence are translated. Headline, KPI labels, chart titles, every table header, the Investigation panes and the whole Platform page stay English. This confirms L10N-1 visually.
- **Text scale 125 %** (forced root 20 px; `textscale_125/1024x768/overview.png`): the sidebar takes about 27 % of the width; KPI labels wrap to three lines ("ENFORCED (DENY / WITHHOLD)"); the header controls grow to about 44 px tall, larger than the content type; the headline wraps mid-number ("p50 / 1.25 ms"). At 1440 the Investigation list truncates hosts to "target…". Setting the pref to 1.25 via import shows **100 %** on the slider (`pref_1.25_clamped_appearance.png`), so 125 % cannot be reached through settings.
- **Light themes** (`arctic`, `paper`): the same structure with a light palette. Teal accent buttons and green ALLOW are close in hue, and the paper theme's donut uses dark red and green. **High Contrast** keeps the coloured KPI borders and adds strong white borders, which is noisier but clear.

## A.3 Contrast: evidence-based measurement
**Method:** WCAG 2.x relative luminance computed from the **actual theme token hex values** in `frontend/src/theme/themes.ts`. Pixel sampling of `pages/1440x900/overview.png` confirms those tokens are what renders: sidebar `#0a1122`, canvas `#060b16`, card `#0f172a`, which match Midnight's `bgSidebar`, `bgApp` and `bgSurface`. Badge text sits on translucent 16 % tints, which were **not** measured; the figures are text token against solid surface.

| Theme | Muted text / surface | Secondary / surface | Accent / surface | Status good / warn / danger on surface | Button text on accent |
|---|---|---|---|---|---|
| Midnight | 6.96 | 12.02 | 7.17 | 9.29 / 10.69 / 6.63 | 5.81 |
| Arctic | 7.58 | 10.35 | 5.47 | 5.48 / 5.02 / 6.29 | 5.47 |
| Obsidian | 7.17 | 12.44 | 14.49 | 10.55 / 12.01 / 6.65 | 15.68 |
| Deep Ocean | 9.48 | 12.03 | 7.98 | 8.89 / 10.24 / 6.35 | 6.48 |
| Nordic | 6.41 | 9.39 | 6.34 | 6.23 / 8.13 / **4.40** | 8.18 |
| Aurora | 8.34 | 12.92 | 6.59 | 9.33 / 10.75 / 6.67 | 6.45 |
| Paper | 7.48 | 10.93 | 5.39 | **4.94** / **4.94** / 6.37 | 5.47 |
| High Contrast | 15.72 | 18.16 | 10.64 | 11.36 / 15.02 / 7.23 | 11.28 |

**Reading:**
1. **Text contrast is not the main problem.** All text tokens pass 4.5:1 except Nordic `statusDanger` at 4.40, which fails as 12 px text.
2. **Status hues are not separable by luminance.** In Midnight, good vs warn is 9.29 vs 10.69 against the same surface, a luminance ratio of about 1.15:1 between them. Against Carbon's ≥ 3:1 rule (research R5), status is distinguishable **only** by icon and label. That is acceptable only if v3 makes the shape and label channels strong.
3. The real legibility failure is **size and weight** (11–12 px muted text, 10 px `kbd`) plus visual noise, not colour contrast.

## A.4 Consequences for v3 (adds to section 6)
- Field-mapping fixes are frontend-only: P0-1, P0-2, P0-8 (send the backend `ReviewStatus` values), P0-9, P0-10.
- v3 must render nothing, or an explicit empty state, for zero-data charts, and must label sample previews.
- The extension must show "Not connected to MIRA Desktop" whenever assessment is unavailable.
- A distinct shape per security state is mandatory (A.3 point 2).
