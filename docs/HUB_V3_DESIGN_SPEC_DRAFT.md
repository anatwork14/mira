# MIRA Intelligence Hub 3.0 — Design Spec DRAFT (UI03: three prototype directions)

**Author:** Opus 5.5 (Principal Product Designer) · **Date:** 2026-11-29 · **Status:** DRAFT for G2. Sonnet implements A, B and C as **functional prototypes behind a switch**; Opus selects one after viewing the rendered prototypes (`reports/HUB_V3_VISUAL_DIRECTION.md`).
**Inputs:** `reports/HUB_V3_BASELINE_DESIGN_AUDIT.md` (incl. Addendum A), `reports/HUB_V3_DESIGN_RESEARCH.md`, `reports/HUB_V3_USER_JOURNEYS.md`. API fields below were read from the live lab on 2026-11-29 (`GET /api/overview`, `/activity`, `/inbox`, `/agents`, `/tasks`, `/governance/approvals`, `/governance/tool-passports`, `/health`, `/knowledge/health`, `/runtime/supervisor`, `/trust`, `/metrics/models`) and from `mira/governance.py` (approval columns) and `mira/contracts.py` (enums).

The three directions differ in **structure, density and character**, not only colour:

| | **A — Porcelain** | **B — Graphite** | **C — Atelier** |
|---|---|---|---|
| Character | Calm, editorial, report-like; whitespace and hairlines; light | Operator console; dense, keyboard-first, three-pane; dark | Guided, human, explanatory; warm paper; light |
| Primary persona fit | Employee / Admin reading status | Developer / Admin triaging fast | Employee / first-time user |
| Navigation | Grouped sidebar (232 px) + centred content column | Icon rail (56 px) + contextual list pane (280 px) + content | Top bar with group tabs + collapsible section sidebar (248 px) with descriptions |
| Content width | Max 1120 px, centred | Full-bleed, pane-based | Max 1280 px; 12-col grid |
| Lists | Hairline rows, 48 px, generous | Table rows, 32 px, j/k keys | Grouped "story" rows and columns by state |
| Detail | Right drawer (520 px) over the page | Persistent inspector pane (420 px) | Inline step-by-step expansion (no drawer) |
| Containers | **No cards**: sections separated by space + 1 px dividers | Panes and tables with 1 px borders; no shadows | **Few panels** (≤ 3 per screen), 12 px radius, soft shadow |
| Type | Be Vietnam Pro, 15 px body | Inter, 14 px body / 13 px tables, JetBrains Mono for IDs | Be Vietnam Pro, 15 px body, larger display |

---

## 0. Shared foundations (all directions)

### 0.1 Prototype switch (must not touch security or the appearance prefs)
- Selected by URL `?proto=A|B|C` (wins) or localStorage key **`mira.hub.v3.proto`** (`"A"|"B"|"C"`). Default for the prototype build: `A`.
- A small segmented control "Prototype A/B/C" sits in the shell (bottom of the sidebar or rail) **only when `import.meta.env.DEV` or `?proto=` is present**.
- **Never write to `mira.hub.appearance.v1`.** The existing 8 themes remain available in Appearance (re-tokening them is UI05/G2); in the prototypes the direction's own palette is active.
- Implementation: `data-proto="A|B|C"` on `<html>`. Tokens are defined per `[data-proto]` in CSS via Tailwind v4 `@theme` plus scoped overrides. Components read **semantic tokens only**.

### 0.2 Semantic token names (identical across directions; values differ, §A/§B/§C)
`--color-canvas`, `--color-sidebar`, `--color-surface`, `--color-elevated`, `--color-border` (dividers, decorative), `--color-border-control` (input and button outlines; ≥ 3:1 vs surface, WCAG 1.4.11), `--color-text-1`, `--color-text-2`, `--color-text-muted`, `--color-accent`, `--color-accent-text` (text on an accent fill), `--color-hover`, `--color-selected`, `--color-focus`, `--color-disabled-bg`, `--color-disabled-text`, plus security states `--state-{allow|hold|deny|unknown|degraded|unsupported|info}` and `--state-…-bg`.

**Rule:** the accent is used **only** for primary action, selection indicator, focus and links. It is never used for a security state (fixes audit CO-1).

### 0.3 Security-state system (shared semantics, per-direction colours)
Status is carried by **shape + icon + word**; colour is the third channel. The 7 state hues cannot all be ≥ 3:1 apart in luminance while also ≥ 4.5:1 on the surface (computed: the minimum pairwise ratio is ≈ 1.0 in every direction), so the shape and label channels are mandatory, not optional (Carbon "at least two of color, shape, symbol").

| State | lucide icon | Badge shape | EN label (default) | VI label |
|---|---|---|---|---|
| ALLOW | `CircleCheck` | **Quiet**: icon + text, no fill, no border | Allowed | Cho phép |
| HOLD | `CirclePause` | Tinted fill, no border | Held | Tạm giữ |
| DENY | `OctagonX` | Tinted fill + 1 px solid border in state colour | Blocked | Đã chặn |
| UNKNOWN | `CircleHelp` | **1 px dashed** border, no fill | Unknown | Chưa rõ |
| DEGRADED | `TriangleAlert` | Tinted fill, no border | Degraded | Suy giảm |
| UNSUPPORTED | `Ban` | 1 px solid border in muted colour, no fill | Not covered | Ngoài phạm vi |
| INFO | `Info` | Text only in the state colour | Info | Thông tin |

**State text on its tinted badge background (computed):** A: ALLOW 4.79, HOLD 5.37, DENY 5.75, DEGRADED 4.86. B (tint alpha-blended on surface): 6.50 / 7.23 / 4.86 / 5.86. C: 4.60 / 5.24 / 5.59 / 5.05. All ≥ 4.5:1.

Badge metrics: height 22 px (A, C) / 20 px (B); padding-x 8 / 6 px; icon 14 px; label in sentence case (**never uppercase**); font = `label` token. An icon-only badge must have `aria-label`, and tooltips repeat the label.

**Raw value → state mapping (single function `toState()`, shared):**

| Source field | Raw value | → State | Shown label override |
|---|---|---|---|
| `request_decision` / `response_decision` | `ALLOW` | ALLOW | — |
| | `WARN` | HOLD | "Held (warning)" |
| | `DENY` | DENY | — |
| `execution_outcome` (shown as **outcome text**, not a second badge) | `FORWARDED` | — | "Sent to destination" |
| | `DELIVERED_TO_CLIENT` | — | "Delivered" |
| | `BLOCKED_BEFORE_UPSTREAM` | — | "Stopped before sending" |
| | `WITHHELD_FROM_CLIENT` | — | "Response withheld" |
| | `HELD_WARN` | — | "Held" |
| | `ERROR_FAIL_CLOSED` | DEGRADED | "Failed closed" |
| | `PASSTHROUGH_UNSUPPORTED` | UNSUPPORTED | "Passed through, not inspected" |
| `inspection_coverage` | `INSPECTED` | (no badge) | — |
| | `PARTIALLY_INSPECTED` / `METADATA_ONLY` | INFO | "Partial inspection" / "Metadata only" |
| | `NOT_INSPECTED` / `UNSUPPORTED` | UNSUPPORTED | "Not inspected" |
| Trust `status` (`/api/trust`) | `UNKNOWN` | UNKNOWN | "Unknown (insufficient evidence)" when `change_reason=insufficient_evidence` |
| | `STALE` | UNKNOWN | "Evidence stale" |
| | `REVIEW` | HOLD | "Needs review" |
| | `HIGH_CONCERN` | DENY palette, **icon `TriangleAlert`** | "High concern" (a trust signal, not a block) |
| | `OVERRIDDEN_MALICIOUS` | DENY | "Marked malicious" |
| | `HIGHER_OBSERVED_TRUST` | ALLOW | "Higher observed trust". **Never** "Safe" |
| Task `state` | `ACTIVE` | ALLOW | "Active" |
| | `CREATED` / `COMPLETED` | INFO | "Created" / "Completed" |
| | `REVOKED` / `EXPIRED` | UNSUPPORTED-style neutral outline | "Revoked" / "Expired" (**not** red) |
| | `FAILED` | DEGRADED | "Failed" |
| Approval `status` | `PENDING` | HOLD | "Waiting for decision" |
| | `APPROVED_ONCE` | ALLOW | "Approved once" (+ "· used" if `consumed=1`) |
| | `DENIED` | DENY | "Denied" |
| | `REVOKED` | neutral outline | "Revoked" |
| Inbox `review_status` | `pending-review` / `resolved` / `rejected` / `unknown` | HOLD / ALLOW / neutral / UNKNOWN | "To review" / "Resolved" / "Dismissed (false positive)" / "Unknown" |
| Inbox `epistemic_label` | `OBSERVATION` · `SUSPICION` · `POLICY_VIOLATION` · `VERIFIED_EVIDENCE` · `CONFIRMED_INCIDENT` | INFO · HOLD · DENY · DENY · DENY | "Observation" · "Suspicion" · "Policy violation" · "Verified evidence" · "Confirmed incident" |
| Model state (`/runtime/supervisor models.*.state`) | `READY` | INFO "Loaded" | if not ready and `profile=="lite"`: INFO "Not loaded (Lite)"; otherwise DEGRADED |
| Core unreachable (fetch error) | — | DEGRADED | "Cannot reach MIRA Core". **Must replace** the sidebar "E5 DEGRADED / KB rev 0" lie |

**Effective decision of an event** = `response_decision ?? request_decision`. **Direction** = `response_decision ? "Response" : "Request"` (as in `ActivityPage.tsx:115`; fixes P0-1/P0-2).

**Reason codes:** an i18n map `reason.<CODE>` → plain sentence, for example `DENY_HOST_DENYLISTED` → "Destination is on the blocklist" / "Đích đến nằm trong danh sách chặn", `DENY_SECRET_EXPOSURE_OUTBOUND` → "Request contained a secret-like value" / "Yêu cầu chứa giá trị giống khóa bí mật", `ALLOW_DETERMINISTIC_CLEAN` → "No policy rule matched" / "Không có quy tắc nào khớp". An unknown code shows the raw code only. The raw code always appears secondary in mono.

### 0.4 Spacing, radius, motion
- **Spacing scale (all):** 4, 8, 12, 16, 20, 24, 32, 48 px (`--space-1…8`). No other values.
- **Radius:** A controls 6 / panels 10 / dialogs 14; B 6 / 8 / 12; C 8 / 12 / 16. Badges in all directions = 6 px (**no pill shapes**).
- **Motion:** A hover 140 ms, panel 200 ms; B 120 / 180; C 160 / 240. Easing `cubic-bezier(.2,.8,.2,1)`. Under reduced motion (OS or in-app pref), drawers and panels **fade only (120 ms)**, with no slide, scale or graph layout animation.
- **Elevation:** A uses a drawer shadow only; B uses none (borders only); C uses one shadow `0 1px 2px rgb(31 27 22 / .06), 0 4px 16px rgb(31 27 22 / .06)` on panels.

### 0.5 Type tokens (rem; the root is 16 px × textScale; scale range must become **0.875–1.25**)
Token names: `display`, `page-title`, `section-title`, `subsection`, `body`, `body-small`, `label`, `caption`, `metric`, `code`. Values per direction below. **Minimum rendered UI text = 12 px (caption) and 13 px for any interactive label.** No arbitrary `text-[10px]/[11px]`. Fonts: Be Vietnam Pro / Inter / JetBrains Mono **bundled locally** (OFL; UI04 pins versions). If bundling is not done yet, the prototype uses the system stack and the review notes it.

### 0.6 Shell requirements common to A/B/C
- **Native:** keep macOS decorations (research R14). The top 40 px of the web header is a drag region (`data-tauri-drag-region`); interactive elements inside it opt out. **[verify-native]**
- **⌘K palette:** a search input with autofocus, results filtered over pages **and** recent hosts (from `/api/activity` `canonical_host`), ↑/↓/Enter, Escape to close, focus returned to the opener (APG dialog).
- **Connection status:** one indicator in the shell. "Connected to MIRA Core" (INFO), or "Cannot reach MIRA Core" (DEGRADED) with Retry. Source: `/api/health` `status`; poll 15 s.
- **Preset (Personal / Developer / Admin / Research):** the default is **Personal** on fresh install and persists in `mira.hub.v3.preset`. Presentation only.
- **Time range** lives **in page headers that use it** (Overview, Activity), not in global chrome.
- **Theme selector** moves to Settings › Appearance (removed from the header).
- **IA (UI08) used by all three:** WORKSPACE (Overview, Activity, Security Inbox) · PROTECTION (Web & Software, AI Connections, Policies) · INTELLIGENCE (Knowledge, Runtime) · SYSTEM (Settings, Diagnostics). Mapping of the 11 old pages: overview→Overview; activity→Activity; investigation→opened from Activity/Inbox (also Activity › event route `#tab=activity&event=`); traces→Runtime › Traces; logs→Diagnostics; trust→Web & Software; graph→Knowledge; lab→Knowledge › Lab tools (Retrieval, Trust calc, Sandbox) **and** Policies › Simulate, **and** Security Inbox (its own page); admin→AI Connections (Agents & Tasks) + Knowledge › Sources & packs; platform→Overview coverage + Policies › Surfaces + Runtime (profiles); appearance→Settings › Appearance. **No page is dropped.** For the prototypes, only Overview, Security Inbox, Investigation and AI Connections are redesigned; the other routes render the existing pages inside the new shell.

### 0.7 Honesty rules visible in all prototypes
- No "you are safe". Overview leads with **coverage**.
- Charts render only with ≥ 6 real data points; otherwise an empty state explains why. No donut when the total is 0 (P0-11).
- Sample or preview data is labelled "Sample data".
- Fields not reported by any API are shown as **"Not reported to the Hub"**, never inferred. This applies today to Browser Companion connection, MCP gateway process state, and budget *consumption* (`/api/tasks` returns limits only).

---

## A — PORCELAIN (light, editorial, card-less)

### A.1 Tokens (hex; contrast vs `surface` #FFFFFF computed)

| Token | Hex | Notes |
|---|---|---|
| canvas | `#F7F8FA` | page background around the content column |
| sidebar | `#F1F3F6` | |
| surface | `#FFFFFF` | content column |
| elevated | `#FFFFFF` + shadow `0 8px 24px rgb(22 24 29 / .12)` | drawer, palette, menus |
| border (divider) | `#E3E6EB` | decorative hairlines |
| border-control | `#878E99` | 3.30:1 on surface |
| text-1 | `#16181D` | 17.76:1 |
| text-2 | `#454B56` | 8.77:1 |
| text-muted | `#646B77` | 5.37:1 (4.83 on sidebar, 4.71 on hover) |
| accent | `#3451D1` | 6.47:1; accent-text `#FFFFFF` 6.47:1 |
| hover | `#EEF0F4` | |
| selected | `#E8ECFB` + 2 px left bar in accent | text-1 on it 15.07:1 |
| focus | `#3451D1`, 2 px ring + 2 px offset | |
| disabled | bg `#F1F3F6`, text `#9AA1AC` (exempt) | |
| ALLOW | `#1E7A46` / bg `#EAF5EE` | 5.35:1 |
| HOLD | `#8A5A00` / bg `#FBF3E2` | 5.93:1 |
| DENY | `#B42318` / bg `#FDECEA` | 6.57:1 |
| UNKNOWN | `#5B6270` / dashed border `#878E99` | 6.13:1 |
| DEGRADED | `#B54708` / bg `#FEF0E6` | 5.43:1 |
| UNSUPPORTED | `#5C4B8A` / outline `#5C4B8A` | 7.42:1 |
| INFO | `#0E6E7E` | 5.91:1 |

### A.2 Type (Be Vietnam Pro; mono JetBrains Mono)
display 2rem/2.5rem 600 · page-title 1.5rem/2rem 600 · section-title 1.125rem/1.625rem 600 · subsection 1rem/1.5rem 600 · **body 0.9375rem/1.5rem 400** · body-small 0.875rem/1.375rem · label 0.8125rem/1.25rem 500 · caption 0.75rem/1.125rem · metric 1.75rem/2.25rem 600 tabular · code 0.8125rem/1.25rem.

### A.3 Shell
- **Sidebar** 232 px (collapsed 64 px; toggle button at the top with `aria-expanded`). Contents: product mark + "MIRA" (16 px/600) + version caption; **group headings** (caption, text-muted, sentence case) WORKSPACE / PROTECTION / INTELLIGENCE / SYSTEM; items 36 px tall, 16 px icon, label = body-small 500; the selected item gets the selected bg + 2 px accent bar. Footer: connection status (one line) + preset selector (compact select).
- **Header** (in the content column, 56 px): breadcrumbs (`Workspace / Security Inbox`, caption) above the page-title row; right side: page-level actions; the global search button "Search ⌘K" (200 px, border-control) sits at the right of the header.
- **Content column** max-width **1120 px**, padding 32 px top / 32 px sides at ≥ 1280; 24 px at 1024; 16 px narrow. Sections are separated by **48 px** and a 1 px divider; **no card containers**.

### A.4 Overview (Porcelain): "status report"
Single column, top to bottom:
1. **Status sentence** (page-title size, text-1). Template: "MIRA is enforcing on **{n} of 3** surfaces." with a body-small line below: "Last decision {relative time of max `activity.events[].timestamp`}. Knowledge revision {`knowledge/health.knowledge_revision`}." `n` counts only surfaces with an API-reported active state. Today that is the Proxy Guard (`/api/health.status=="ok"` and ≥ 1 event in window); Browser Guard and MCP Gateway are **"Not reported to the Hub"**, so `n` cannot exceed 1. **This is the honest headline (P0-6).**
2. **Coverage list** (section "What MIRA covers here"): 3 rows, 56 px each, columns: surface name (subsection) · scope description (body-small text-2) · status badge.
   - *Proxy Guard*: "Explicit HTTP/HTTPS proxy only". Badge from health and recent events.
   - *Browser Guard*: "Chromium extension rules (DNR)". Badge UNKNOWN "Not reported to the Hub".
   - *MCP Gateway*: "Local stdio tools only". Badge INFO "{passports.length} tool passport(s) reviewed".
   - Below the list: **"Not covered"** row (UNSUPPORTED badge): "QUIC/HTTP3, pinned TLS, WebSockets, non-HTTP traffic, remote MCP servers." plus, if `overview.metrics.unsupported_count>0`: "{n} flows passed through without inspection in this window."
3. **Needs attention** (section): rows from `/api/inbox` cases with `review_status=="pending-review"` (max 3; "View all {count}" link → Inbox) and `/api/governance/approvals` with `status=="PENDING"` (max 3 → AI Connections › Approvals). Row: state badge (from the case `timeline[*].request_decision`, worst first) · `destination_scope` (body 500) · plain finding from `findings[0]` (+N) · relative time of the last `timeline.timestamp`. Empty: "Nothing needs your attention right now." (INFO), with **no** "safe" wording.
4. **Recent decisions** (section, time range select in the section header: 1 h / 24 h / 7 d, default 24 h): the last 8 events from `/api/activity?limit=8`. Row: time (caption) · `canonical_host` · effective-decision badge · outcome text · plain reason from `reason_codes[0]`. Click → Investigation drawer.
5. **Totals line** (body-small, text-2, no cards): "{observed_flows} observed · {forwarded_requests} sent · {blocked_requests} stopped · {withheld_responses} withheld · {warn_count} held". Fields come from `overview.metrics.*` (fixes P0-9).
6. **What you can do** (section, 4 text links with icons): Review Security Inbox · Check a website or software (→ Web & Software search) · Review AI approvals · Appearance & language.

Developer/Admin presets add one more section, "Pipeline", after 5: `p50_latency_ms`, `p95_latency_ms`, `model_invocations`, `cache_hits/cache_misses`, `queue_depth` in a 5-column **text** row (metric token), with no chart unless ≥ 6 buckets.

### A.5 Security Inbox (Porcelain): list + right drawer
- **Header:** title "Security Inbox", description "Grouped events that were blocked, held or flagged. Reviewing records your decision; it does not change policy." Filter tabs (underline style): To review (`pending-review`) · Resolved · Dismissed · All, each with a count.
- **List** (full column width, 64 px rows, hairline dividers). Columns:
  1. Worst state badge from `timeline[].request_decision/response_decision` (DENY > HOLD > ALLOW).
  2. `destination_scope` (body 500) with `epistemic_label` mapped below (caption).
  3. Plain finding (`findings[0]`, +N more) (body-small).
  4. Outcome summary from `execution_outcomes` deduplicated, as outcome text.
  5. Events `flow_ids.length`.
  6. Last seen = max `timeline[].timestamp` (relative).

  Sorting: last seen, newest first. 25 rows per page with a pager (fixes the 6,625 px page).
- **Drawer** 520 px (focus-trapped, Escape closes, focus returns to the row):
  - title = `destination_scope`;
  - "What happened": the timeline list (time · method · decision badge · outcome text · reasons mapped);
  - "Why": findings mapped plus `trust_context` mapped (trust indicator);
  - "Evidence": `verified_evidence_ids`, or "No verified evidence attached; decided by deterministic policy";
  - "Policy": `policy_version`;
  - "Suggested next step": `safe_next_step` (body).
- **Footer actions**, sending the **real** `ReviewStatus` values (fixes P0-8):
  - **Mark resolved** → `POST /api/inbox/{case_id}/review {status:"resolved"}`
  - **Dismiss as false positive** → `POST /api/feedback {feedback_type:"FALSE_POSITIVE", target_scope: destination_scope, reason, entity_id: case_id}`, then review `{status:"rejected"}`
  - **Reopen** → `{status:"pending-review"}`

  Confirmation toast: "Recorded. Policy is unchanged."

### A.6 Investigation (Porcelain): drawer from Activity/Inbox plus a full page
- **Route:** `#tab=activity&event={event_id}` opens a **640 px drawer**; "Open full page" expands it to a single-column page at 1120 px.
- **Sections** in order, each with a subsection heading:
  1. **What**: `canonical_host` (section-title), `http_method`, direction, `timestamp` (absolute + relative), `status_code`, `content_type`.
  2. **Decision**: effective-decision badge (large, 28 px) with request and response decisions listed separately.
  3. **Why**: each `reason_codes[]` as a sentence plus mono code; `matched_rule_ids` (mono); `categories`.
  4. **Evidence**: `evidence_ids[]` as links to Knowledge (`onNavigateGraph`), or the empty sentence.
  5. **Outcome**: outcome text from `execution_outcome`; inspection coverage badge; `latency_ms` (2 decimals); `model_invoked` ("AI model consulted: yes/no", `model_version`); `cache_hit`.
  6. **Next step**: `safe_resolution` (body).
  7. **Trace** (collapsed by default; Developer preset expanded): stage rows from `/api/traces/{flow_id}` as rendered today by `TemporalTracePage.tsx`; if absent: "No stage trace was recorded for this event (fast path)."

### A.7 AI Connections (Porcelain): one page, four sections
- **Mediation legend** at the top (3 inline items, each a badge plus a one-line explanation): **Gateway-mediated**: "Calls pass through MIRA's local MCP gateway and are enforced". **Advisory**: "AI model output informs; it can never grant permission". **Not supported**: "Remote MCP servers are not mediated".
- **Section "Approvals"**: list of `/api/governance/approvals` (newest first). Row: status badge · `tool_id` @ `tool_revision` · `principal_id` → `task_id` · `destination` · `data_classification` · expires (relative `expires_at`). Row click → **Focus dialog** (560 px), with fields: action digest (`action_digest` mono, truncated with copy), tool, revision, resource scope (`resource_scope`), destination, data class, expected side effect (`expected_side_effect`), policy (`applicable_policy`), evidence (`evidence_ids_json` parsed). Note: "Arguments are bound by digest; any change invalidates this approval."
  - If `mandatory_prohibition` is truthy: a banner "This action is prohibited by mandatory policy and cannot be approved", and **Approve once is not rendered**.
  - Buttons: **Approve once** (accent) → `POST /api/governance/approvals/{id}/decide {decision:"APPROVE_ONCE"}` · **Deny** → `{decision:"DENY"}` · for `APPROVED_ONCE` and not consumed: **Revoke** → `{decision:"REVOKE"}`. Header `X-MIRA-Admin-Token` comes from a masked input in the dialog (memory only, cleared on close). **No "always" option exists anywhere.** Backend error codes (`MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN`, `APPROVAL_NOT_FOUND`) are shown verbatim plus a plain sentence.
  - Empty: "No approval requests yet. Requests appear when a gateway-mediated tool call needs a person's decision."
- **Section "Tools"**: one row per `/api/governance/tool-passports` passport. Name = `server_identity` · revision `current_tool_revision` · drift badge (`schema_drift_detected` → HOLD "Schema changed; review required", otherwise INFO "Schema matches review"). Expand inline to a **10-row definition list** (never a single score): publisher provenance, server identity, package integrity, tool schema integrity, reviewed capabilities (list), known side effects (list), vulnerability evidence (list, or "None recorded"), evidence coverage, task authorization, current tool revision.
- **Section "Agents"**: `/api/agents` rows: `display_name` (or `agent_id`) · `principal_type` · `runtime_origin` · `trust_tier` · status badge · created (`created_at`).
- **Section "Tasks"**: `/api/tasks` rows: task badge (`state`) · `objective_summary` · agent `agent_id` · scope summary ("{allowed_domains.length} domains · {allowed_tools.length} tools · max data {max_data_class}") · expires `expires_at`. Expand to show the full lists and the **budget limits** (`budget.max_requests`, `max_bytes_out`, `max_bytes_in`, `max_external_calls`, `max_writes`, `max_tool_calls`, `max_duration_seconds`) under the label **"Limits (usage not reported to the Hub)"**, plus delegation (`delegation_depth`, `parent_task_id`) and the signature algorithm. Action **Revoke task** (only if ACTIVE/CREATED) → Focus dialog with the admin token → `POST /api/tasks/{task_id}/revoke`.

---

## B — GRAPHITE (dark, dense operator console, three-pane)

### B.1 Tokens (contrast vs `surface` #17181C)

| Token | Hex | Notes |
|---|---|---|
| canvas | `#0E0F11` | app background, rail |
| sidebar (list pane) | `#121316` | |
| surface | `#17181C` | content pane |
| elevated | `#1E2025` | inspector, menus, palette |
| border | `#26282E` | |
| border-control | `#6B707B` | 3.57:1 |
| text-1 | `#ECEDEF` | 15.14:1 |
| text-2 | `#B4B7BE` | 8.83:1 |
| text-muted | `#8E929B` | 5.69:1 (5.96 on sidebar, 5.17 on hover) |
| accent | `#8EA4FF` | 7.52:1; accent-text `#0E0F11` 8.13:1 |
| hover | `#1F2126` | |
| selected | `#252A3D` + 2 px left bar accent | text-1 on it 12.14:1 |
| focus | `#8EA4FF` ring 2 px | |
| disabled | bg `#1A1B1F`, text `#5C6069` | |
| ALLOW | `#4CC38A` / bg `rgb(76 195 138 / .12)` | 8.01:1 |
| HOLD | `#E2B340` / bg `rgb(226 179 64 / .12)` | 9.09:1 |
| DENY | `#F2685F` / bg `rgb(242 104 95 / .14)` | 5.85:1 |
| UNKNOWN | `#A0A6B0` dashed | 7.24:1 |
| DEGRADED | `#F0883E` / bg `rgb(240 136 62 / .12)` | 7.01:1 |
| UNSUPPORTED | `#B79AF2` outline | 7.53:1 |
| INFO | `#5BC0DE` | 8.48:1 |

### B.2 Type (Inter; mono JetBrains Mono for IDs, hosts in tables, codes)
page-title 1.25rem/1.75rem 600 · section-title 1rem/1.5rem 600 · subsection 0.875rem/1.25rem 600 · **body 0.875rem/1.375rem** · **table/body-small 0.8125rem/1.25rem** · label 0.8125rem/1rem 500 · caption 0.75rem/1rem · metric 1.25rem/1.75rem 600 tabular · code 0.8125rem/1.25rem. No display size (consoles don't need heroes).

### B.3 Shell
- **Icon rail** 56 px (canvas). 4 group icons (Workspace `LayoutDashboard`, Protection `ShieldCheck`, Intelligence `Network`, System `Settings`) at 40×40 targets, tooltips; the selected group gets an accent bar. At the bottom: connection dot (with text tooltip and `aria-label`), preset menu, prototype switch.
- **List pane** 280 px (sidebar colour, resizable 240–360, collapsible with `[`). Top: group title + the group's pages as a vertical list (32 px rows). Below: a **contextual list** for the current page (Inbox cases, Activity events, Approvals) so the content pane can be the detail.
- **Content area:** 44 px **toolbar** (breadcrumb `Workspace › Security Inbox` in caption + page filters + the "⌘K" search field at 240 px) and panes below.
- **Keyboard:** `j/k` move in lists, `Enter` opens, `Esc` closes the inspector, `g i` Inbox, `g o` Overview, `g a` AI Connections, `?` shortcut sheet (dialog).

### B.4 Overview (Graphite): "console"
Two columns in the content pane (60/40 split at ≥ 1280; stacked < 1280).
- **Left, "Coverage matrix"** (table, 36 px rows): columns Surface · Scope · State · Last signal · Source. Rows Proxy Guard / Browser Guard / MCP Gateway / Knowledge / AI models:
  - Knowledge: `knowledge_revision`, `active_evidence_count`, `e5_status`.
  - AI models: `models.qwen.state`, `models.e5.state`, `profile`.
  - "Source" column names the API (for example `/api/health`), which gives developer transparency.
  - A final row "Not covered" (UNSUPPORTED) lists the limits.
- **Left, below: "Counters"** as a compact 2×4 key/value grid (no cards, 1 px separators): observed_flows, forwarded_requests, blocked_requests, withheld_responses, warn_count, unsupported_count, p50/p95 latency, model_invocations. Values use the metric token.
- **Right, "Live decisions"**: a stream of the newest 20 `/api/activity` events (live toggle using `/api/activity/stream` as today), 28 px rows: time (mono caption) · state glyph badge (icon-only + aria-label) · `canonical_host` (mono) · reason sentence (truncate) · `latency_ms`. Clicking a row opens the **inspector** (B.6) on the right, replacing the stream; Esc returns.
- **Right, top strip "Needs attention"**: 2 counters as buttons: "{n} to review" (→ Inbox filter) and "{m} approvals waiting" (→ Approvals).

### B.5 Security Inbox (Graphite): triage table + inspector
- **List pane** (contextual): case list, 52 px rows: line 1 = worst-state glyph + `destination_scope` (mono); line 2 = finding sentence (caption) + relative time. Filter chips at the top: To review / Resolved / Dismissed / All.
- **Content pane, table view (default when no case is selected)**: TanStack table with **sticky header**. Columns: State · Destination (`destination_scope`) · Finding · Label (`epistemic_label`) · Outcomes · Events · Trust (`trust_context` indicator) · Review · Last seen. 32 px rows; sortable; 50 rows per page; multi-select checkboxes for **bulk "Mark resolved"** (loops real POSTs; partial failures listed).
- **Inspector** (420 px, elevated, right; persistent while a case is selected): header `destination_scope` + review badge; tabs **Timeline** (`timeline[]` as 28 px rows) · **Evidence** (`verified_evidence_ids`, `policy_version`, `trust_context`) · **Next step** (`safe_next_step`). Footer: buttons R (resolved), F (dismiss as false positive), O (reopen), with keyboard hints. Same API calls as A.5.

### B.6 Investigation (Graphite): three-pane
- **List pane:** events (`/api/activity`, filters decision, direction, category, `q`). Rows: glyph · host (mono) · method · reason (caption) · latency. 32 px rows.
- **Center pane**, a vertical **decision timeline** (stepper with connector lines), one row per stage: Observed (`timestamp`, `http_method`, `canonical_host`) → Assessed (`categories`, `model_invoked`, `model_version`, `cache_hit`) → Decided (request decision, response decision, `reason_codes` sentences, `matched_rule_ids`) → Dispatched/Withheld (`execution_outcome` text, `status_code`) → Coverage (`inspection_coverage`). Then **stage spans** from `/api/traces/{flow_id}` as horizontal bars with ms labels (a real waterfall only when spans exist).
- **Inspector (right, 420 px):** Evidence (`evidence_ids` links → Knowledge; empty sentence), Policy (rule ids), Next step (`safe_resolution`), and **Raw** (a collapsible JSON of the event, read-only, copy button). The raw view exists for developers; it is hidden in the Personal preset.

### B.7 AI Connections (Graphite): tabs over one table each
Toolbar tabs: **Approvals ({pending})** · **Tools** · **Agents** · **Tasks**. Each tab is a dense table, with the inspector on the right.
- **Approvals table columns:** Status · Tool@rev · Principal · Task · Destination · Data class · Created · Expires. Inspector shows the A.7 fields; actions **Approve once / Deny / Revoke** under the same rules, plus an inline masked admin-token field in the inspector footer (memory only). The mandatory-prohibition banner replaces the approve button.
- **Tools table:** Server identity · Revision · Drift · Evidence coverage · Task authorization. The inspector shows the 10 dimensions as a two-column key/value list (mono values).
- **Agents table:** Agent · Type · Origin · Trust tier · Status · Created.
- **Tasks table:** State · Objective · Agent · Domains (count) · Tools (count) · Max data · Expires. Inspector: full scopes, the limits block (labelled "Limits; usage not reported"), delegation, signature alg, **Revoke task** (admin token).
- **Mediation column:** every table row has a mediation glyph: `Router` "Gateway-mediated" (approvals, tools); `Sparkles` "Advisory" (model-derived fields only); `Ban` "Not supported" (shown only as a static row "Remote MCP servers: not mediated" at the bottom of Tools).

---

## C — ATELIER (warm light, guided, explanatory)

### C.1 Tokens (contrast vs `surface` #FFFDF9)

| Token | Hex | Notes |
|---|---|---|
| canvas | `#F6F3EE` | |
| sidebar | `#EFEAE2` | |
| surface | `#FFFDF9` | panels |
| elevated | `#FFFFFF` + C shadow | |
| border | `#E4DDD2` | |
| border-control | `#928775` | 3.48:1 |
| text-1 | `#1F1B16` | 16.85:1 |
| text-2 | `#4A4238` | 9.72:1 |
| text-muted | `#6A6156` | 5.98:1 (5.07 on sidebar, 5.21 on hover) |
| accent (ink) | `#2F4A7A` | 8.68:1; accent-text `#FFFFFF` 8.82:1 |
| hover | `#F2EDE5` | |
| selected | `#E6ECF5` | text-1 on it 14.41:1 |
| focus | `#2F4A7A` 2 px ring | |
| disabled | bg `#EFEAE2`, text `#A39A8D` | |
| ALLOW | `#2F7A4F` / bg `#E9F3EC` | 5.14:1 |
| HOLD | `#865A08` / bg `#F8EEDB` | 5.94:1 |
| DENY | `#A8321F` / bg `#F9E7E3` | 6.58:1 |
| UNKNOWN | `#6A6156` dashed | 5.98:1 |
| DEGRADED | `#A34B0B` / bg `#FBEBDD` | 5.79:1 |
| UNSUPPORTED | `#6A4E8C` outline | 6.71:1 |
| INFO | `#2C6E78` | 5.73:1 |

### C.2 Type (Be Vietnam Pro; mono JetBrains Mono)
display 2.25rem/2.75rem 600 · page-title 1.75rem/2.25rem 600 · section-title 1.25rem/1.75rem 600 · subsection 1.0625rem/1.5rem 600 · **body 0.9375rem/1.6rem** · body-small 0.875rem/1.375rem · label 0.875rem/1.25rem 500 · caption 0.8125rem/1.125rem · metric 2rem/2.5rem 600 · code 0.8125rem/1.25rem. Larger, friendlier sizes; captions at 13 px minimum.

### C.3 Shell
- **Top bar** 56 px (canvas): product mark + "MIRA"; **group tabs** WORKSPACE / PROTECTION / INTELLIGENCE / SYSTEM as text tabs (label size, underline 2 px accent when active); right side: search field "Ask where to go… ⌘K" (280 px), connection status chip, preset select.
- **Section sidebar** 248 px (collapsible to 0 with a visible "Show sections" button). It lists the pages of the active group, each a 2-line item: name (label 500) + a one-line description (caption text-muted), for example "Security Inbox: things MIRA grouped for you to review".
- **Content:** max 1280 px, 12-column grid, 24 px gutters; page header = page-title + a 1–2 sentence explanation (body text-2) + primary action on the right.

### C.4 Overview (Atelier): "Today, three questions"
- **Band of three panels** (equal columns, ≥ 1024; stacked narrow), each answering one question (section-title as a question):
  1. **"What is protected?"**: coverage list as in A.4 item 2, in plain sentences ("Web traffic sent through MIRA's proxy is checked before it leaves this computer.") with the badges.
  2. **"What isn't?"**: the "Not covered" items as a bulleted list, plus the `unsupported_count` sentence, plus a link "Why?" to the docs/limitations panel (static text from `docs/LIMITATIONS.md`).
  3. **"What needs you?"**: count of `pending-review` cases plus pending approvals as large metric numbers (metric token), each with a button ("Review 3 cases", "Decide 1 approval"). Zero: "Nothing is waiting for you."
- **Guided "Recent activity, explained"** (full-width panel below): the last 6 events from `/api/activity`, each as a sentence row. Template: "{time} — A {request|response} to **{canonical_host}** was **{decision label}** because {reason sentence}. {outcome text}." Leading state badge. Click → Investigation story (C.6).
- **"Things you can do"** (row of 4 large text buttons with icon + description): Review Inbox · Check a site or software · Approve or deny AI actions · Make MIRA easier to read (Appearance).
- No charts on the Personal preset. The Developer preset adds a collapsible "Technical details" panel with the counters from `overview.metrics.*` as a definition list.

### C.5 Security Inbox (Atelier): board by review status
- **Three columns** (12-col grid, 4 + 4 + 4): **To review** (`pending-review`) · **Resolved** (`resolved`) · **Dismissed** (`rejected`); an extra "Unknown" column only if any case has `unknown`. Column header: name + count + one-line explanation.
- **Case tile** (surface, 12 px radius, 16 px padding, ≤ 140 px tall): worst-state badge + epistemic label (caption); `destination_scope` (subsection); finding sentence (body-small, 2 lines max); footer "{flow_ids.length} events · last {relative}".
- **Moving a case** uses **buttons on the tile** ("Mark resolved", "Dismiss as false positive", "Reopen"), not drag-and-drop. Each sends the A.5 API calls; a keyboard-accessible alternative is built in because these are plain buttons. Optimistic move with rollback on error plus an error toast.
- **Opening a tile** expands it **in place** to full grid width (no drawer), showing the story layout (C.6 sections) for that case: timeline, why, evidence, policy, next step.

### C.6 Investigation (Atelier): "story" with numbered steps
A single column (max 760 px reading width, centred in the grid) of **numbered steps**, each a panel with a question heading:
1. **"What happened?"**: sentence + facts (`canonical_host`, `http_method`, direction, `timestamp`, `status_code`).
2. **"What did MIRA decide?"**: large badge (32 px) + "Request: {request_decision} · Response: {response_decision}".
3. **"Why?"**: `reason_codes` sentences (bulleted) + raw codes in mono caption + `matched_rule_ids` + `categories`.
4. **"What evidence was used?"**: `evidence_ids` or the explicit empty sentence; "AI model consulted: {model_invoked ? `yes (${model_version})` : 'no'}".
5. **"What actually happened to the traffic?"**: outcome text + inspection coverage badge + `latency_ms`.
6. **"What should I do next?"**: `safe_resolution` + buttons: "Report a mistake" (if a related inbox case exists: the A.5 dismiss flow; otherwise `POST /api/feedback` with `entity_id=event_id`) and "See related activity" (Activity filtered with `q=canonical_host`).

"Technical trace" is a collapsed panel at the end (`/api/traces/{flow_id}`).

### C.7 AI Connections (Atelier): guided sections with explanations
- **Intro panel** (full width): "MIRA can check AI tool calls that go through its local gateway. It cannot see AI tools that connect directly to remote servers." Three mediation badges with one sentence each (as in A.7).
- **"Decisions waiting for you"** (panel): pending approvals as large rows: tool name + sentence "**{principal_id}** wants to use **{tool_id}** on **{resource_scope}** → **{destination}** (data: {data_classification})". Buttons **Approve once** / **Deny** inline. Opening a row shows the Focus dialog with all fields, the digest note and the admin-token field; the same mandatory-prohibition rule applies. Past decisions sit below in a collapsed "History" list.
- **"Tools MIRA has reviewed"** (panel): passports as tiles (2 per row): `server_identity`, revision, drift badge. "See all 10 checks" expands the 10-row list in plain-language labels with values.
- **"Agents and their tasks"** (panel): agents as headings; their tasks underneath as sentence rows: "{objective_summary}: allowed {n} domains, {m} tools, data up to {max_data_class}; {state}; expires {relative}". "Limits" disclosure (budget limits, "usage not reported"); **Revoke task** button (admin token dialog).

---

## D. Implementation notes for Sonnet (prototype scope)
1. **Pages to build per direction:** Overview, Security Inbox (new route `#tab=inbox`), Investigation (event route), AI Connections (new route `#tab=ai`), plus the shell. Other routes reuse the existing pages inside the new shell.
2. **Shared, direction-agnostic modules first:** `toState()` mapping, `StatusBadge` v3 (shape and icon per §0.3), reason-code i18n map (EN and VI for at least the codes present in the lab: `ALLOW_DETERMINISTIC_CLEAN`, `DENY_HOST_DENYLISTED`, `DENY_SECRET_EXPOSURE_OUTBOUND`, `DENY_PROMPT_INJECTION_DETECTED`, `DENY_CONFIRMED_VULNERABLE_VERSION`, plus whatever `/api/activity` returns), `Dialog`/`Drawer` with a focus trap, `api` additions `decideApproval(id, decision, token)` and an inbox review with the correct enum.
3. **Direction-specific code** is limited to layout components (`ShellA/B/C`, `OverviewA/B/C`, …) and tokens. The mapping and API layer is shared, so the comparison is about design, not data.
4. **All P0 field fixes** (P0-1, -2, -8, -9, -10) are applied in the shared layer so every prototype shows true data. Prototype screenshots for selection: each direction × {Overview, Inbox, Investigation (DENY event and ALLOW event), AI Connections (with and without a pending approval if the lab can produce one through the real gateway flow, otherwise the empty state)} at 1440×900 and 1024×768, EN + VI, 100 % and 125 %.
5. **Not in prototypes:** theme re-tokening of the 8 legacy themes, onboarding, extension, native chrome changes. These are G3 work after a direction is chosen.
6. **Do not** change backend code, CSP or Tauri config for the prototypes. If the native app cannot fetch data (P0-5), prototypes are evaluated on the web build, and P0-5 is handled as a separate security-reviewed change.
