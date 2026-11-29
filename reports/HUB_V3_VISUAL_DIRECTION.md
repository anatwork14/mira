# UI03 — Visual Direction Decision

**Reviewer:** Opus 5.5 · **Date:** 2026-11-29 · **Prototypes:** commits `342c943` (A Porcelain), `ba47371` (B Graphite), `de5e7fa` (C Atelier) on `feat/mira-intelligence-hub-v3`, on the shared layer `5f41d13`.

## Decision: **A — Porcelain** is the base direction, with specific ideas taken from B and C (listed below)

## 1. What I actually viewed
24 screenshots from `reports/hub_v3/v3_selfcheck/`, opened with the Read tool as six 2×2 contact sheets (each tile 960×540, top 16:9 of the page):
- **A:** `overview_1440x900_en_100`, `inbox_case_1440x900_en_100`, `investigation_deny_1440x900_en_100`, `ai_1440x900_en_100`, `overview_1440x900_vi_125`, `inbox_1024x768_en_100`, `ai_dialog_pending_1440x900_en_100`, `investigation_deny_1024x768_vi_125`
- **B:** `overview_1440x900_en_100`, `inbox-case_1440x900_en_100`, `activity-deny_1440x900_en_100`, `ai_1440x900_en_100`, `overview_1440x900_vi_125`, `inbox_1024x768_en_100`, `ai-mandatory_1440x900_en_100`, `ai-tools_1440x900_en_100`
- **C:** `overview_1440x900_en_s1`, `inbox_story_1440x900_en_s1`, `investigation_1440x900_en_s1`, `ai_1440x900_en_s1`, `overview_1440x900_vi_s1.25`, `inbox_1024x768_en_s1`, `ai_dialog_MANDATORY_1440x900_en_s1`, `investigation_1024x768_en_s1`

**Not viewed:** the other 109 self-check images (including A's mandatory-prohibition dialog, Activity drawer and 125 % EN variants). No native-window view exists (Screen Recording not granted).

**Data provenance seen:** approvals in all three prototypes come from `reports/hub_v3/tools/launch_proto_hub.py`, which seeds a file-backed governance DB through the **real** `GovernanceStore.request_approval / decide_approval`. The tool passport is the backend's built-in sample, and A, B and C all label it "Sample data". Both are honest, but screenshots must say "lab-seeded".

## 2. Why A
1. **The calmest and clearest answer to "what is protected / not / what needs me".** The Overview headline "MIRA is enforcing on 1 of 3 surfaces" with a 4-row coverage list reads correctly at a glance. It is honest (Browser Guard "Not reported to the Hub", MCP "Sample data", explicit "Not covered" row) without being alarming.
2. **It meets the brief's "premium, calm, native-like" bar best.** It has no card soup, only one accent, quiet ALLOW, and DENY as the only bordered badge. The hierarchy comes from type and space, not boxes.
3. **It scales.** At VI 125 % (`overview_1440x900_vi_125`, `investigation_deny_1024x768_vi_125`) the type grows cleanly, with no wrapped labels and no clipped controls. The Vietnamese diacritics render well in Be Vietnam Pro.
4. **It serves all four personas.** The Personal default is not flooded, while Developer and Admin can get density back through presets (see B borrowings) without changing the language.
5. **Why not B as the base:** B is excellent for experts (the decision timeline and the triage table are the best of the three). But as a default it is dense and dark-only. At VI 125 % the coverage matrix wraps badly ("Tin hiệu gần nhất" in a narrow column, 4–5-line cells), and the live stream truncates hosts ("target.lo…"). That is too heavy for the Employee journey.
6. **Why not C as the base:** C is the most explanatory (the three-question Overview and the plain-language rows are great), but it spends a lot of space on panels and the top-bar plus section-sidebar double navigation. The top bar wraps at VI 125 % (the group tabs break onto two lines), and the Inbox board leaves empty columns ("Resolved: Nothing here").

## 3. What we take from B and C (mandatory in the final spec)

| From | Idea | Where in final |
|---|---|---|
| B | **Decision timeline** (Observed → Assessed → Decided → Dispatched → Coverage) plus real **stage spans** | Investigation (replaces A's long definition list) |
| B | **Triage table** with sticky header, sortable columns and multi-select bulk "Mark resolved" | Security Inbox in Developer/Admin presets (Personal keeps A's list) |
| B | **Graphite tokens** as the dark scheme | Theme "System / Light (Porcelain) / Dark (Graphite)" |
| B | Keyboard shortcuts (`j/k`, `g i`, `g o`, `?` sheet) | Shell, all presets |
| B | "Source" transparency (counters labelled "/api/overview, all time") | Runtime/Diagnostics and the Developer-preset Overview "Pipeline" section |
| C | **"What isn't covered"** as an explicit bulleted list, plus "the Hub has no report from Browser Guard or MCP Gateway" | Overview coverage section |
| C | Plain-language **sentence rows** ("A request to **x** was **blocked** because …") | Overview "Recent decisions" in the Personal preset |
| C | Approval dialog copy "There is no 'always allow'" plus inline mandatory banner | AI Connections approvals |
| C | Two-line nav descriptions | Shown as **tooltips** and in the ⌘K palette, not in the sidebar |

## 4. Must-fix list before or during G3 (A-based)
1. **Needs attention ordering and labels.** Pending cases whose worst decision is ALLOW (for example "Allowed · evil.local") appear between blocked items. Sort DENY > HOLD > others, and lead such rows with the `epistemic_label` ("Observation") rather than a green "Allowed".
2. **Inbox responsive rule.** At 1024 px A's row wraps outcome and events onto a ragged second line (`inbox_1024x768_en_100`). Define a column-collapse rule: below 1200 px, hide Outcome and Events into the drawer and keep State · Destination · Finding · Last seen.
3. **Investigation layout.** Adopt B's 5-step timeline plus stage spans; keep A's drawer-to-full-page pattern and typography.
4. **Content width.** List pages (Activity, Inbox, AI Connections tables) may extend to 1440 px; reading pages (Overview, Investigation, Settings) stay at 1120 px. The current A pages leave about 35 % of a 1440 screen as empty canvas.
5. **Dark scheme.** Map Graphite values onto the same semantic tokens. The 8 legacy themes are re-tokened onto the same names (UI05).
6. **Prototype labels.** Remove "Hub 3 · A" and the A/B/C switch from the final shell. Keep the version from one source (`package.json`).
7. **Approvals in the real product.** The lab dashboard keeps governance **in memory** (per `launch_proto_hub.py` notes), so the shipped Hub will usually show the **empty state**. Design and screenshot the empty state as the default, and label seeded screenshots "lab-seeded".
8. **Sample tool passport.** Keep the "Sample data" label until the backend serves a live registry (no backend change in scope).
9. **P0-5 is BLOCKING for UI24.** The native app cannot fetch non-IPC endpoints (CSP **and** missing CORS; `reports/hub_v3/NATIVE_CSP_P0-5_EVIDENCE.md`). **Recommendation, which needs the security review:** route all Hub API calls through one allow-listed Tauri IPC command that forwards to the core on loopback, keeping `connect-src` strict and adding **no** CORS wildcard to the backend.
10. **VI coverage.** All v3 strings in EN and VI; breadcrumbs and the AI dialog must follow the locale (A's EN screenshots are fine; verify VI for every dialog).
