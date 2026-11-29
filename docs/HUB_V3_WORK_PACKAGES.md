# MIRA Hub 3.0 — G3 Work Packages (three parallel Sonnet forks)

**Owner:** Opus 5.5 · **Date:** 2026-11-29 · **Spec:** `docs/HUB_V3_DESIGN_SPEC.md` (final) + `reports/HUB_V3_VISUAL_DIRECTION.md` (must-fix list).
**Branch model:** each fork works in its **own git worktree** on its own branch from the same base (`wp1/…`, `wp2/…`, `wp3/…` off `feat/mira-intelligence-hub-v3` **after K0**). The orchestrator merges into `feat/mira-intelligence-hub-v3` in the order WP1 → WP2 → WP3. No push, no main.
**Hard rules for every WP:**
- Edit **only** files in your scope. Anything else is a request to the orchestrator.
- No backend, CSP, Tauri-capability or MV3-permission change (except WP1-X, gated).
- No fabricated data; sample data labelled.
- EN + VI strings.
- Small commits ending with the attribution line.

## K0 — Kickoff contract (WP1 owner, ~30–45 min, merged BEFORE WP2/WP3 start)
It makes the three scopes disjoint. Deliver in one commit:
1. **Directories:**
   - `frontend/src/v3/ui/` (component barrel, WP1)
   - `frontend/src/v3/pages/workspace/` (WP2)
   - `frontend/src/v3/pages/platform/` (WP3)
   - `frontend/src/v3/i18n/{core,workspace,platform}.ts`
   - `frontend/src/v3/data/{workspace,platform}.ts`
2. **`frontend/src/v3/ui/index.ts`:** exports every component named in spec §5. Each is implemented, or a **working minimal version** with the final prop types (so WP2/WP3 compile against the real API; WP1 refines the internals later without changing props).
3. **Page registry `frontend/src/v3/pages/registry.ts`** (WP1-owned), lazy-importing `./workspace/index` and `./platform/index`. Each index exports `Record<PageId, React.LazyExoticComponent>`. K0 creates both index files with the **current A pages re-exported** (`A/OverviewA`, `A/InboxA`, `A/InvestigationA`, `A/ActivityA`, `A/AiConnectionsA`) and legacy pages for the rest. **After K0, `pages/workspace/**` belongs to WP2 and `pages/platform/**` to WP3.**
4. **i18n merge:** `i18n.ts` (WP1) merges `core` + `workspace` + `platform` dictionaries. Existing keys are moved into `i18n/core.ts`. After K0, `i18n/workspace.ts` belongs to WP2 and `i18n/platform.ts` to WP3. Key prefixes: WP2 `ws.*` and `reason.*`; WP3 `pf.*`, `ext.*`, `onb.*`.
5. **Data split:** `data.ts` keeps the existing shared hooks and is **read-only for WP2/WP3** (WP1 may fix bugs there). New hooks go to `data/workspace.ts` (WP2) and `data/platform.ts` (WP3). The low-level client stays in `frontend/src/api.ts` (WP1-owned); WP2/WP3 request new client functions through the orchestrator, or call `fetch` via the WP1 helper `apiRequest()` exported in K0.

---

## WP1 — Foundation: tokens, fonts, design-system components, shell, theming, migration, cleanup

**Scope (exclusive):**
- `frontend/src/v3/{tokens.css,base.css,fonts.css,fonts/**,ui/**,components/**,context.ts,state.ts,nav.ts,types.ts,time.ts,i18n.ts,i18n/core.ts,data.ts,V3App.tsx,LegacyPages.tsx,pages/registry.ts}`
- `frontend/src/v3/shell/**` (new; move `A/Shell.tsx` and `A/Palette.tsx` here)
- deletion of `frontend/src/v3/{A,B,C,proto.ts}` at the end
- `frontend/src/theme/**`, `frontend/src/main.tsx`, `frontend/src/index.css`, `frontend/src/api.ts`, `frontend/index.html`, `frontend/package.json` (only to drop unused deps or fonts), `frontend/vite.config.ts`
- `desktop/src-tauri/**` (**WP1-X only**)

**Deliverables:**
1. Tokens for Porcelain, Graphite and the 8 legacy themes re-tokened (spec §1; fix Nordic danger; border-control ≥ 3:1), all on `data-theme`.
2. Appearance migration to `mira.hub.appearance.v2` (spec §1.1) with unit tests:
   - v1 midnight is kept;
   - fresh install gives `system`;
   - textScale is clamped into 0.875–1.25;
   - v1 is left untouched.
3. Fonts: Be Vietnam Pro + JetBrains Mono only (drop Inter files after confirming no use); `font-display: swap`; licences kept.
4. Every spec §5 component, with an a11y unit test each (focus trap/return for Dialog and Drawer; Tabs arrow keys; DataTable keyboard row open; `ChartContainer` empty below 6 points).
5. Shell per spec §4:
   - sidebar collapse with `aria-expanded`;
   - breadcrumbs;
   - ⌘K palette with search over pages, hosts and actions;
   - keyboard shortcuts plus the `?` sheet;
   - connection banner;
   - preset persistence (default Personal);
   - language toggle;
   - Tauri drag region;
   - overlay sidebar below 900 px.
6. Remove the prototype switch, B and C, and "Hub 3 · A"; one version source.
7. **WP1-X (gated, do NOT start without the orchestrator's written GO after the independent security review):** P0-5 fix. Recommended design: a single allow-listed Tauri IPC forwarder (GET/POST to `127.0.0.1:<core_port>` for `/api/*` paths only; no arbitrary URLs), `api.ts` switched to it inside Tauri, CSP unchanged, no CORS wildcard. Includes a written threat note.

**Acceptance checks (WP1):**
- `npm run build` and `vitest` pass. New tests for migration and every component.
- `grep -R "text-\[1[01]px\]\|uppercase\|data-proto" frontend/src/v3` returns nothing.
- A token contrast script (committed under `reports/hub_v3/tools/`) prints ≥ 4.5:1 for text tokens and state-on-tint, and ≥ 3:1 for border-control, for **all 10 schemes**. Output is saved to `reports/hub_v3/contrast_tokens.txt`.
- Screenshots of the shell (Overview route) in Porcelain, Graphite and High Contrast × EN/VI × 100/125 % × 1440/1024/390 → `reports/hub_v3/v3/wp1/`.
- Existing `mira.hub.appearance.v1` users see no theme change (test plus screenshot with a seeded v1 midnight).

---

## WP2 — Workspace pages: Overview, Activity, Security Inbox, Investigation, Web & Software (Trust Passport)

**Scope (exclusive, after K0):**
- `frontend/src/v3/pages/workspace/**`
- `frontend/src/v3/data/workspace.ts`
- `frontend/src/v3/i18n/workspace.ts`
- tests under `frontend/src/v3/pages/workspace/**`

**Deliverables:** spec §6 items 1–5 using only `frontend/src/v3/ui`:
1. **Overview**:
   - honest coverage with the bulleted "Not covered" list;
   - Needs attention sorted DENY > HOLD > other, epistemic label first for non-blocked;
   - C-style sentence rows (Personal) or compact rows (Developer/Admin);
   - Pipeline metrics with `source`;
   - totals from `overview.metrics.*` (P0-9).
2. **Activity**: DataTable, real filters, live SSE, sanitized export, pagination, responsive hidden columns.
3. **Security Inbox**:
   - list (Personal) or triage table with bulk resolve (Developer/Admin);
   - drawer;
   - real `ReviewStatus` values; false positive = feedback + `rejected` (P0-8);
   - case fields from the real API (P0-10).
4. **Investigation**: drawer → full page; `PolicyDecision` + `DecisionTimeline` + spans + evidence + next step; raw JSON only in Developer/Admin (P0-1).
5. **Web & Software**: Destinations and Software tabs; Trust Passport drawer with plain-language fields and the heuristic disclaimer.
6. **Reason-code map** `reason.*` in EN/VI for every code present in the lab data (`/api/activity`, `/api/inbox`), with a raw-code fallback.

**Acceptance checks (WP2):**
- Vitest for each page with fixture responses copied from real lab JSON (add fixtures under the WP2 test dir):
  - ALLOW and DENY events render the correct badge and outcome;
  - inbox actions post `resolved` / `rejected` / `pending-review`;
  - no donut or chart below 6 points;
  - Overview `n` surfaces ≤ 1 with current APIs.
- Live check against the running lab (`http://127.0.0.1:8088`): resolve one case and reopen it (it really changes `review_status`); screenshot before and after.
- Screenshots: each page × Porcelain/Graphite × EN/VI × 100/125 % × 1440/1024 + Investigation DENY and ALLOW + Trust Passport → `reports/hub_v3/v3/wp2/`, with a contact sheet.
- No `fetch` outside `data/workspace.ts`; no hard-coded English in TSX (`grep` check in tests).

---

## WP3 — Platform pages + onboarding + extension: AI Connections, Policies, Knowledge, Runtime, Diagnostics, Settings/Appearance, Onboarding, Browser Extension

**Scope (exclusive, after K0):**
- `frontend/src/v3/pages/platform/**`
- `frontend/src/v3/data/platform.ts`
- `frontend/src/v3/i18n/platform.ts`
- `extension/{popup.html,options.html,src/popup.ts,src/options.ts,fonts/**}`
- extension tests under `extension/tests/**` (add, don't weaken)
- **Not** `extension/manifest.json` or `extension/src/background.ts` (permissions and enforcement unchanged; read only)

**Deliverables:** spec §6 items 6–13:
1. **AI Connections**:
   - approvals list/table + Focus dialog (approve once / deny / revoke via `POST /api/governance/approvals/{id}/decide` with `X-MIRA-Admin-Token` from a memory-only field; mandatory prohibition hides approve; "There is no 'always allow'");
   - designed empty state as the default;
   - tools (10 dimensions, "Sample data");
   - agents;
   - tasks (limits only; revoke with token).
2. **Policies**: surfaces table + simulator ("No network side effects").
3. **Knowledge**: graph (tokens, legend, ≤ 35 nodes, list alternative, inspector), search, lab tools (DetailList instead of JSON), sources & packs (revoke confirm), feedback review.
4. **Runtime**: models, profile switch, restart core (Tauri), metrics with units and source, Traces tab.
5. **Diagnostics**: logs explorer + health.
6. **Settings**:
   - Appearance studio with real components and the "Sample data" preview, 10 schemes, scale 87.5–125 %, and the migration note UI (reads WP1's prefs API only);
   - preset;
   - enterprise pilot read-only;
   - about.
7. **Onboarding**: 3 steps, skippable, nothing installed, Lite without a model download.
8. **Extension**: popup and options redesign (spec §6.13).
   - Disconnected state is honest (P0-12).
   - Assessment and enforcement are separate.
   - No hard-coded lab port.
   - Options persist to `chrome.storage`.
   - Bundled fonts.
   - **`manifest.json` byte-identical.**

**Acceptance checks (WP3):**
- Vitest per page with real-shaped fixtures:
  - approve flow sends `APPROVE_ONCE` with the token header;
  - the mandatory case renders no approve button;
  - the token is not persisted (localStorage/sessionStorage empty after dialog close);
  - tasks show "usage not reported";
  - the appearance preview is labelled sample.
- Live check against the proto launcher (`reports/hub_v3/tools/launch_proto_hub.py`, file-backed governance): one real `APPROVE_ONCE` and one `DENY`; screenshots before and after. The default lab shows the empty state, also screenshotted.
- Extension:
  - `npm run build && npm test` pass (existing 3 plus new);
  - `git diff --exit-code extension/manifest.json extension/src/background.ts`;
  - popup screenshots for connected (if the native host is available) and disconnected states, light and dark, 320 and 360 px wide.
- Screenshots of every page × Porcelain/Graphite × EN/VI × 100/125 % × 1440/1024 → `reports/hub_v3/v3/wp3/` + contact sheet.

---

## Integration and review (orchestrator + Opus)
1. Merge WP1 → WP2 → WP3. Conflicts should be impossible by construction; any conflict means a scope breach and is reported.
2. Full regression (UI23): Python 365, Rust, extension, frontend, live Docker 12/12, browser and MCP qualification.
3. Opus G4 design acceptance on the **merged** build (screenshot sets from all three WPs plus a fresh full-app set). Native-app acceptance (UI25) only after WP1-X, if approved, and a real Tauri-window capture path.
