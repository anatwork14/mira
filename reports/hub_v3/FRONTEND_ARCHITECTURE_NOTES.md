# Hub V3 — Frontend Architecture Notes (Phase 1, read-only)

Author: Sonnet 5.5 · 2026-11-29 · Worktree `mira-wt-hub-v3`, branch `feat/mira-intelligence-hub-v3`, base commit `4bdd2a9` (UI is "MIRA Hub 2.1", `v0.8.0-beta.4` string in `src/i18n/translations.ts`). No product code or CSS was changed in Phase 1.
Paths are relative to the worktree root unless stated. Screenshots: `reports/hub_v3/baseline/` (index: `baseline/index.json`).

## 1. Baseline numbers (measured 2026-11-29)

| Check | Command | Result |
|---|---|---|
| Frontend install | `cd frontend && npm ci` | OK, 4 s (6 deps, 13 devDeps; npm cache kept outside the repo) |
| Frontend tests | `npx vitest run` | **1 file, 4 tests passed**, 1.2 s |
| Frontend build | `npm run build` (= `tsc -b && vite build`) | OK, 2.6 s. Output is **deterministic**: it rewrote the tracked `mira/dashboard/static/dist/` with byte-identical files (`git status` stayed clean) |
| Extension install | `cd extension && npm ci` | OK (1 devDependency, typescript) |
| Extension build | `npm run build` (= `tsc`) → `extension/dist/` (gitignored) | OK |
| Extension tests | `npm test` (= `node --test tests/extension.test.mjs`) | **3 passed**. **Must build first**: the test imports `extension/dist`, so `npm test` on a fresh clone fails until `npm run build` has run (it failed once for exactly this reason) |
| Python tests | `.venv/bin/python -m pytest tests/ -q` / plus `benchmarks/test_live_qualification.py` | **359 passed** / **365 passed** (the "365" in the brief = tests/ + 6 live-qualification tests). 2.7 s |
| Live Docker qualification | `docker/qualify_live.py` against the lab | 12/12 passed (this is the 12-test live suite, not the 43-case cumulative suite) |
| Rust tests | not run in Phase 1 (no cargo target dir provisioned yet) | pending |

Web build performance on this Mac (headless Chromium, localhost, uncompressed): first paint 56 ms, first contentful paint 148 ms, DOMContentLoaded/load 90 ms, 10 resources, 1,515 KB transferred, JS heap ~10 MB (Overview tab). These are baseline reference numbers for UI23, not user-experience claims.

### Bundle size (`mira/dashboard/static/dist/`, total 1,888,517 bytes of assets)
| File | Raw | gzip |
|---|---|---|
| `assets/index-*.js` (main: React, ECharts 6.1, TanStack Table, lucide, all shared code) | 1,324,759 B | 439,884 B |
| `assets/KnowledgeGraphPage-*.js` (Cytoscape, lazy) | 456,118 B | 145,633 B |
| `assets/index-*.css` (Tailwind 4 output) | 25,693 B | – |
| 11 lazy page chunks | 3.8–13.8 KB each | – |
Vite warns that the main chunk exceeds 500 kB. ECharts is not split out of the main chunk.

## 2. How to run the real app with real backend data

All commands use the worktree. Keep `PYTHONDONTWRITEBYTECODE=1`.

**A. Docker lab serving this worktree (used for all baseline screenshots)**
```bash
cd mira-wt-hub-v3
./docker/ca/generate_demo_ca.sh            # CA output dir docker/ca/out is gitignored
cp -R <frozen-checkout>/models ./models    # models/ is gitignored, 2.3 GB; the compose file also hard-codes the frozen checkout's models path
COMPOSE_PROJECT_NAME=docker docker compose -f docker/docker-compose.yml up -d --build
# Hub: http://127.0.0.1:8088/   health: curl http://127.0.0.1:8088/api/health
PYTHONPATH=<worktree> <python with pydantic> docker/qualify_live.py   # run from a scratch cwd; it creates .mira/ in the cwd
docker compose -f docker/docker-compose.yml down
```
Compose project name `docker` reuses the lab's existing telemetry volume (`docker_mira_telemetry`, real history). Use another project name for a fresh volume. The dashboard container mounts `../` read-only, so **after `npm run build` the container serves the new dist immediately** (reload the page).
The documented CA step is mandatory: without it `mira-proxy` restarts in a loop (`cp: cannot stat '/certs/mitmproxy/*'`).

**B. Vite dev server against the live lab (fast UI iteration)**
```bash
cd frontend && npx vite --port 5173 --strictPort      # open http://localhost:5173/  (use localhost, not 127.0.0.1: Vite binds IPv6 ::1)
```
`frontend/vite.config.ts` proxies `/api` to `http://127.0.0.1:8088`, so the dev UI uses the lab's real data.

**C. Seeded standalone hub (no Docker)** — pattern in `mira-video-production/production/launch_mira_demo_server.py` (read only): seeds a data dir through the real engines and runs `create_live_dashboard_app(telemetry_db_path=…, knowledge_db_path=…)` under uvicorn. Direct form: `MIRA_TELEMETRY_DB=… MIRA_KNOWLEDGE_DB=… python -m uvicorn mira.runtime:create_live_dashboard_app --factory --port 8099`. The two env vars are required: the default `/var/lib/mira/…` is not writable on a normal Mac (documented command in `docs/QUICKSTART.md` fails with PermissionError without them).

**D. Existing native build (read-only)** — `<frozen-checkout>/dist/native-full/MIRA.app`.
`HOME=<scratch> MIRA_ENABLE_PROXY=0 <app>/Contents/MacOS/mira-desktop` runs it with all data isolated under `<scratch>/.mira` (the shell's data root is `$HOME/.mira`, `desktop/src-tauri/src/main.rs:mira_home_dir`). It starts a core sidecar on the first free port from 8088 (63500 in my run), serving the Hub with an empty data dir. SIGTERM on `mira-desktop` stops its children cleanly. **Window screenshots of the native shell need macOS Screen Recording permission, which has not been granted; not attempted** (see STATUS).

## 3. Source layout (exact paths)

```
frontend/
  index.html                   inline pre-paint theme script (reads localStorage key mira.hub.appearance.v1), <html data-theme="midnight" class="dark">, a stray <template id="mira-workspaces"> with old page names
  vite.config.ts               react + @tailwindcss/vite; build.outDir = ../mira/dashboard/static/dist (tracked in git); /api proxy
  tsconfig.json
  package.json                 react 18.3, react-dom, @tanstack/react-table 8, cytoscape 3.30, echarts 6.1.0, lucide-react 0.475; dev: vite 6, vitest 3, tailwind 4, @playwright/test, testing-library
  src/main.tsx                 ThemeProvider + App
  src/App.tsx (312 lines)      the whole shell: NAV array, sidebar, header (preset select, time-range select, theme select, palette button), hash router, command palette, mobile nav, lazy page switch
  src/api.ts (142)             fetch wrapper `reqJson` + `api.*` (≈45 endpoints under /api/…)
  src/index.css (87)           Tailwind import + :root CSS variables (midnight defaults), density vars, focus ring, reduced-motion, forced-colors
  src/theme/themes.ts (485)    ThemeId (8 themes), AppearancePrefs, VALID_ACCENTS, COLOR_VISION_PALETTE, validateAppearancePrefs, resolveThemeTokens
  src/theme/ThemeContext.tsx   (140) writes ~30 CSS variables on <html>, data-theme/data-density/data-reduced-motion, root font-size, persists prefs
  src/workspace/presets.ts     (124) 4 workspace presets (personal/developer/admin/research): widget lists + default time range; layout key mira.hub.layout.v1
  src/i18n/translations.ts     (86) dictionary EN/VI + t(), formatNumber(), formatDurationMs()
  src/components/DesignSystem.tsx (221) MetricCard, StatusBadge, EmptyState, ErrorBanner, LoadingSkeleton, DetailDrawer, EChartBox  (the only shared components)
  src/contracts/desktopContracts.ts (86) types for desktop IPC contracts
  src/pages/ (11 lazy pages)   OverviewPage 327, ActivityPage 171, InvestigationPage 268, TemporalTracePage 162, DevOpsLogsPage 119, TrustSoftwarePage 140, KnowledgeGraphPage 163, LabInboxPage 179, AgentsAdminPage 125, PlatformControlPage 200, AppearanceStudioPage 270
  src/App.test.tsx             4 tests (jsdom)
  e2e/qa_hub_v2.mjs, qa_hub_v21.mjs   Playwright QA scripts (not wired into `npm test`; screenshots go to reports/screenshots/v21)
extension/   manifest.json (MV3), popup.html (inline CSS, 340 px), options.html (inline CSS), src/background.ts (6.8 KB), src/popup.ts (1.3 KB), tests/extension.test.mjs, native-messaging/ (install/uninstall scripts + host manifest template), dist/ (built, gitignored)
desktop/src-tauri/   tauri.conf.json, capabilities/default.json, src/main.rs (323 lines), Cargo.toml, icons/
native/crates/       mira-browser-policy, mira-contracts, mira-daemon, mira-ipc, mira-mcp-gateway, mira-mcp-server, mira-native-host, mira-runtime (Rust; not touched)
mira/dashboard/app.py          FastAPI app, mounts /assets and serves the SPA index from static/dist (lines ~161-174)
mira/runtime.py                create_live_dashboard_app(...) factory (env vars MIRA_TELEMETRY_DB, MIRA_KNOWLEDGE_DB, …)
tests/                         39 Python test files; dashboard-related: test_dashboard.py, test_hub_v2.py, test_phase7_adapters_dashboard.py, test_phase8_feedback_dashboard.py, test_phase85_cli_hub.py, test_phase9_governance_hub.py
```

### Navigation / IA today (`src/App.tsx` NAV, 11 flat items, hash route `#tab=<id>[&event=<id>]`)
overview · activity (Live Activity) · investigation · traces (Temporal & Traces) · logs (Logs & AI Metrics) · trust (Trust & Software) · graph (Knowledge Graph) · lab (Lab & Inbox) · admin (Agents & Admin) · platform (Platform & Surfaces) · appearance. Groups (`monitor/investigate/intelligence/govern`) exist in data but the sidebar renders no group headings. The preset only filters which of these items show (`presets` arrays in NAV; e.g. `admin` tab hidden for the `personal` preset). Header controls: command-palette button (Cmd/Ctrl+K), workspace preset select, time-range select, theme select, Appearance button. There is no breadcrumb, page header, workspace/connection indicator, global search beyond the palette (which only lists pages), or sidebar toggle (collapse exists only as an Appearance preference).

### Theme system
- Tokens: `ThemeTokens` in `themes.ts` (≈35 fields: bgApp/bgSidebar/bgSurface/bgElevated, borders, three text levels, accent/accentHover/accentContrast, selectionBg, focusRing, disabled*, input*, tooltip*, status good/warn/danger/neutral (+bg), chartSeries[6], chartGrid/Axis, graph node colours). Applied as CSS variables by `ThemeContext.tsx`; components use `bg-[var(--…)]` classes.
- Themes: midnight (default), arctic (light), obsidian, deep-ocean, nordic, aurora, paper (light), high-contrast. `theme: "system"` maps only to midnight/arctic.
- `AppearancePrefs` v1: theme, accent (default/teal/blue/indigo/emerald/amber), density (compact/comfortable/spacious → `--card-pad`, `--section-gap`), textScale **clamped to 0.9–1.2**, sidebarCollapsed, reducedMotion, chartPatterns, colorVisionPalette, locale (en|vi). Persisted in `localStorage["mira.hub.appearance.v1"]`; import/export JSON limited to 8 KB; invalid values fall back silently to defaults (migration note for UI05: any new fields must keep `validateAppearancePrefs` semantics and must not override stored explicit choices).
- Text scale is applied as `documentElement.style.fontSize = round(scale*16)px`, so only rem-based sizes scale. Measured: 1.1 → 18 px, 1.2 → 19 px, **1.25 → clamped to 19 px** (125% is not reachable through settings).
- Status colours are separate tokens (`--status-good/warn/danger/neutral`) and `StatusBadge` (DesignSystem.tsx:39) maps a status string to one of four colour/icon groups; 24 status strings are hard-coded in three arrays (good / warn / danger), everything else falls into the neutral group; anything unmapped renders as grey "?" (this is how every proxy ALLOW event with decision `UNKNOWN` appears in Investigation).
- Not tokenised: `KnowledgeGraphPage` Cytoscape container uses a hard-coded `#070d19` background (visible in light themes); ECharts options read `chartSeries/Grid/Axis` from tokens; 11 `bg-teal-500/600` uses plus a few `text-teal-400/emerald-400/amber-400` and `border-teal-500` Tailwind palette classes bypass tokens.

### Fonts (measured, not assumed)
- `src/index.css` sets `font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`. **No `@font-face`, no font files, no CDN**: Inter is not bundled. Chromium's platform-font report on this Mac: UI text renders in the system font `.SF NS`; `font-mono` text renders in `Menlo`. `document.fonts` has 0 registered faces. So the baseline look depends on the OS; Windows/Linux would fall to Segoe UI/Roboto. Vietnamese diacritics render only through the system font's coverage.
- Type scale in code (Tailwind utility counts across `src/**/*.tsx`): `text-xs` ×100, `text-sm` ×33, `text-[11px]` ×26, `text-[10px]` ×2, `text-base` ×1, `text-lg` ×3, `text-2xl` ×1. Computed sizes on Overview: 12 px (25 leaf text nodes), 24 px (8), 14 px (4), 18 px (1), 11 px (1). `uppercase` ×2 and `tracking-wider` ×2 as class names (the all-caps metric labels visible in the screenshots were not traced to their source). Radii: `rounded-lg` ×92, `rounded-xl` ×41. `font-semibold` ×45.

### Presets, widgets, i18n
- `workspace/presets.ts`: widgets `kpis` (mandatory), `timeseries`, `decisions`, `destinations`, `governance`, `diagnostics`; user layout stored in `mira.hub.layout.v1`; Overview "Customize Layout" edits it; mandatory widgets cannot be hidden (tested).
- i18n: ~35 keys only (nav labels, preset names, a few Overview/Appearance strings). Everything else is hard-coded English in the pages, so Vietnamese mode is mixed-language (see `baseline/locale_vi/*.png`). Number formatting localises decimal commas (`1,25 ms`).

### Tauri shell (`desktop/src-tauri/`)
- `tauri.conf.json`: productName "MIRA Desktop", version `0.9.0-alpha.1`, identifier `org.mira.desktop`, one window "MIRA Desktop — Security Intelligence Hub" 1360×880 resizable, **default OS title bar (no custom chrome, no `decorations`/`titleBarStyle` settings, no drag-region markup in the web UI)**, `frontendDist: ../../mira/dashboard/static/dist`, CSP `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ipc: http://ipc.localhost; frame-ancestors 'none'`.
- `capabilities/default.json`: window `main`, permissions `core:default` only.
- `main.rs`: starts bundled sidecars (embedding, core, daemon; proxy only if `MIRA_ENABLE_PROXY=1` = explicit consent gate), tray icon + menu, `mira_runtime_lifecycle` command, duplicate-process guard via the daemon socket. Core port is the first free from 8088. Existing build is ad-hoc signed (`codesign` reports adhoc).

### Extension UI (`extension/`)
`popup.html`: 340 px wide, inline `<style>` duplicating Midnight colours as literals (no tokens, no theme/locale support), two cards (assessment rows: Desktop/Daemon, Origin, Trust Status, Trust Index, Evidence Coverage, KB Revision + advice text + "Open MIRA Desktop / Hub" button which opens `http://127.0.0.1:8088/#tab=platform`). `popup.ts` sends `ASSESS_ORIGIN` to the service worker. `options.html`: one `<select id="profile">` with 4 permission profiles **and no script at all** (the select has no handler, nothing is persisted) — a control that does nothing. `manifest.json`: MV3, permissions `nativeMessaging, activeTab, storage, declarativeNetRequest`; the same page is also the `side_panel`.

### Test layout
`frontend/src/App.test.tsx` (4 tests: shell + 8-theme selector render; appearance-pref validation rejects bad values; mandatory widgets; EN/VI localisation keeps canonical codes) — no page-level, a11y, or visual tests. `frontend/e2e/*.mjs` are manual Playwright scripts. `extension/tests/extension.test.mjs` (3 tests on `dist` build: non-http scheme → unsupported, disconnected without chrome.runtime, DNR anti-rollback). Python UI-adjacent tests listed above. Rust tests live under `native/crates/*`.

## 4. Baseline observations backed by captured evidence (for UI00 cross-check; Opus owns the design audit)
File names refer to `reports/hub_v3/baseline/`.
1. **Overview metric inconsistency**: `pages/1440x900/overview.png` shows "Observed Flows 0" next to "Allowed 250 / Enforced 32" for the same window.
2. **Empty-data chart is not empty**: `native_firstrun/overview.png` (0 flows) draws a full three-segment donut (Allowed / Held / Denied) with no data.
3. **First-run status**: native first-run shows "DEGRADED" and "E5 DEGRADED" with no explanation of what is degraded.
4. **Investigation**: ALLOW proxy events appear as grey `UNKNOWN` (`pages/1440x900/investigation.png`); event header reads "GET · · 2026-…" with an empty path field; "No explicit block reason recorded" for allowed events.
5. **Internal IDs shown as UI text**: headings contain "(UI08)…(UI16)" (`TemporalTracePage`, `DevOpsLogsPage`, `LabInboxPage`, `AgentsAdminPage`).
6. **API down**: error state is a bare "Failed to fetch" banner (`states/error_api_down/*.png`) while the sidebar simultaneously reports "E5 Status DEGRADED / KB rev 0" — the failed health call is rendered as a product state.
7. **Long lists**: Activity page is 6,515 px tall (150 rows, no pagination/virtualisation); Trust & Software catalog is 130 rows on one page (`pages/1440x900/activity.png`, `trust.png`).
8. **Trust Passport** exists as a drawer on Trust & Software (`interactions/trust_row_click.png`, real fields: canonical ID, publisher, category, official source, provenance, policy approved). That screenshot is a full-page capture, so the fixed drawer only covers the first viewport height (capture artefact, not an app bug).
9. **Approval flow and onboarding do not exist** in the baseline UI: approvals/tool passports appear only as a count line ("Tool Passports: n · Pending Approvals: n") on Platform & Surfaces; no first-run flow. The Admin page's token field renders as a grey label ("Optional X-MIRA-Admin"). Approvals API (`/api/governance/approvals`) and tool passports (`/api/governance/tool-passports`) are called but not browsable.
10. **Graph**: searching `demo-cli` returns "No graph edges matched" (the lab KB graph has python/vscode/Microsoft; `interactions/graph_search_demo_cli.png`); `graph_search_python.png` is the populated case. Container background is hard-coded dark.
11. **Extension**: popup shows "Desktop / Daemon: Connected" next to "UNSUPPORTED" although no native host is installed in the test profile (`extension/popup_real_extension.png`); options page select is inert (above).
12. **Vietnamese**: navigation/preset names translated, page content and metric labels stay English (`locale_vi/overview.png`).
13. **Text scale**: maximum reachable 120% (19 px); at forced 125% root size see `textscale_125/` for overflow/wrapping.
14. **Build artefact in git**: the built SPA (`mira/dashboard/static/dist/**`) is tracked; any UI change will produce large binary-like diffs with content-hashed file names (hashes are stable for identical source).

## 5. Open items / constraints for the next phases
- Native window chrome (title bar, window controls, drag regions) is not captured: needs Screen Recording permission or a Tauri-side capture command (not available in the baseline binary).
- Rust tests, native lifecycle, installed-app checks, and performance probes beyond the web numbers above are UI23 work.
- `reports/hub_v3/baseline/` is 241 PNGs / 48 MB: decide whether screenshots are committed or kept as untracked artefacts before the first commit.
- Tooling written in Phase 1 (new files only, under `reports/hub_v3/tools/`): `capture_baseline.mjs`, `capture_extension.mjs`, `capture_native_firstrun.mjs`.
