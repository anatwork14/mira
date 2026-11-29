# UI02 — MIRA Intelligence Hub 3.0: User Journeys (supported capabilities only)

**Author:** Opus 5.5 · **Date:** 2026-11-29
**Rule:** every journey step maps to something that exists today: a backend route in `mira/dashboard/app.py`, a frontend call in `frontend/src/api.ts`, a Tauri command in `desktop/src-tauri/src/main.rs`, or an extension message in `extension/src/*.ts`. Steps that do not exist are listed as **NOT SUPPORTED** and must not be designed as working UI. Where the API exists but no UI does, the step is marked **UI GAP**: v3 builds UI on the existing endpoint, with no backend change.

## 0. Capability inventory (source of truth for v3 screens)

| Capability | Backend route(s) | Frontend today | v3 home (UI08 IA) |
|---|---|---|---|
| Health, overview counters | `GET /api/health`, `/api/overview` | Overview | WORKSPACE › Overview |
| Live activity, stream, export | `GET /api/activity`, `/api/activity/stream`, `/api/events/{id}` | Live Activity (live toggle, sanitized export) | WORKSPACE › Activity |
| Security Inbox (cases + review) | `GET /api/inbox`, `POST /api/inbox/{id}/review` | Inside "Lab & Inbox" (Acknowledge, Report FP) | WORKSPACE › Security Inbox |
| Investigation (event detail, trace) | `GET /api/events/{id}`, `/api/traces`, `/api/traces/{id}` | Investigation (**P0-1 field bug**), Temporal & Traces | Opened from Activity/Inbox as a master–detail view; Traces under INTELLIGENCE › Runtime › Traces |
| Temporal observation graph | `GET /api/temporal/graph` | Temporal & Traces | Investigation tab "Sequence" + Runtime › Traces |
| Domain trust profiles | `GET /api/trust`, `/api/trust/{scope}` | Trust & Software | PROTECTION › Web & Software |
| Software catalog + Trust Passport | `GET /api/software`, `/api/software/{id}`; Tauri IPC `software.check`, `trust.passport` | Trust & Software (drawer "Trust Passport — …") | PROTECTION › Web & Software |
| Agents, task manifests, revoke | `GET /api/agents`, `/api/tasks`, `POST /api/tasks/{id}/revoke` | Agents & Admin (admin-token field) | PROTECTION › AI Connections |
| Human approvals | `GET /api/governance/approvals`, `POST /api/governance/approvals/{id}/decide` | Count only (**UI GAP, P0-3**) | PROTECTION › AI Connections › Approvals |
| MCP Tool Trust Passports (10 dimensions) | `GET /api/governance/tool-passports` | Count only (**UI GAP, P0-4**) | PROTECTION › AI Connections › Tools |
| Protection surfaces (Browser Guard, Proxy Guard, MCP Gateway) status | `GET /api/knowledge/health`, `/api/runtime/supervisor` (+ static capability text) | Platform & Surfaces | Overview "Coverage" + PROTECTION › Policies |
| Policy simulator (non-mutating) | `POST /api/simulator/run` | Lab & Inbox › Policy Flight Simulator | PROTECTION › Policies › Simulate |
| Knowledge graph + evidence inspector | `GET /api/knowledge/graph` | Knowledge Graph | INTELLIGENCE › Knowledge |
| Retrieval (exact / hybrid / adaptive) | `POST /api/knowledge/search`, `/api/knowledge/adaptive` | Lab › Retrieval Playground | INTELLIGENCE › Knowledge › Search |
| Knowledge sources, packs, revoke pack, exposures | `GET /api/knowledge/sources`, `/packs`, `POST /packs/revoke`, `GET /exposures` | Agents & Admin metrics (partial) | INTELLIGENCE › Knowledge › Sources & Packs |
| Trust calculator / assessment sandbox (read-only, no network) | `POST /api/lab/trust-calc`, `/api/lab/assess` | Lab | INTELLIGENCE › Knowledge › Lab tools |
| Feedback (submit / review) | `GET/POST /api/feedback`, `POST /api/feedback/{id}/review` | API client only | Inbox case "Report false positive" + Knowledge › Feedback review |
| Runtime metrics, models, retrieval metrics | `GET /api/metrics/runtime`, `/models`, `/retrieval` | Logs & AI Metrics, Overview level 3 | INTELLIGENCE › Runtime |
| Runtime supervisor + profile switch | `GET /api/runtime/supervisor`, `POST /api/runtime/profile`; Tauri `mira_runtime_lifecycle` | Platform (profile select, restart core in Tauri) | INTELLIGENCE › Runtime |
| Logs (allowlisted fields), stream | `GET /api/logs`, `/api/logs/stream` | Logs & AI Metrics | SYSTEM › Diagnostics |
| Settings (read) | `GET /api/settings` | — | SYSTEM › Settings (read-only display) |
| Enterprise overview | `GET /api/enterprise/overview`, `GET /enterprise` (server page) | Not in React Hub | SYSTEM › Settings › Enterprise pilot (link and read-only summary), admin preset only |
| Appearance prefs (local only) | localStorage `mira.hub.appearance.v1` | Appearance Studio | SYSTEM › Settings › Appearance |
| Browser Companion | Extension `ASSESS_ORIGIN` → native host; DNR ruleset | Popup and options | Separate surface (UI18); Hub links to its status |

**NOT SUPPORTED. Never design these as working:**
- Remote MCP servers (`UNSUPPORTED`).
- QUIC/HTTP3, pinned TLS, WebSockets and non-HTTP traffic: shown as "not covered".
- Windows and Linux personal deployment (unverified).
- External OIDC login.
- Automatic phishing detection without a denylist or feed entry.
- "Allow always" approvals.
- Automatic CA install or system proxy change.
- A calibrated "safety probability".
- Blocking execution of already-downloaded binaries (needs MDM/EDR).

Sources: `docs/LIMITATIONS.md`, `reports/MCP_GATEWAY_QUALIFICATION.md`, `reports/HUMAN_APPROVAL_QUALIFICATION.md`, `docs/TRUST_SCORE.md`.

## 1. Employee: "I just want to work safely" (preset: Personal; v3 default)

**Context:** non-technical. Gets a block or warning while browsing or downloading, and wants to know what happened and what to do.

| Step | User need | Supported capability | v3 screen behaviour |
|---|---|---|---|
| 1 | Open MIRA and see if protection is on **and where it applies** | `/api/health`, `/api/knowledge/health`, supervisor | Overview → **Coverage** row: Proxy Guard on/off (explicit proxy only), Browser Guard status, MCP Gateway (local stdio only). An explicit "Not covered" line lists QUIC, pinned TLS and non-HTTP. No "you are safe". |
| 2 | "Something was blocked, why?" | `/api/activity`, `/api/events/{id}` (`request_decision`, `response_decision`, `reason_codes`) | Activity row → detail panel. A plain-language reason is derived from reason codes (an i18n mapping per code, with the raw code kept as secondary text). |
| 3 | Understand that a block is not proof of malware | Existing copy `overview.boundary` | Shown in the detail panel next to the decision, not as page footnote. |
| 4 | Is this site or software trustworthy? | `/api/trust/{scope}`, `/api/software/{id}`, Trust Passport | Web & Software → Trust Passport: score **or UNKNOWN**, coverage %, reason. Label: "Trust index is a heuristic, not a probability of safety". |
| 5 | "I think this is a mistake" | `POST /api/inbox/{id}/review` (FP), `POST /api/feedback` | "Report false positive" in the detail panel. Confirmation states that it is recorded for human review and does not unblock automatically. |
| 6 | Change look / language | Appearance prefs | Settings › Appearance, with a note that appearance never changes security policy. |

**Out of scope for this persona:** latency KPIs, model residency, knowledge revisions, graph. These are hidden in the Personal preset (presentation only).

## 2. Developer: "Protect my machine and my AI tools without slowing me" (preset: Developer)

| Step | Need | Supported capability | v3 behaviour |
|---|---|---|---|
| 1 | Set up: profile, proxy, CA (explicit, user-controlled) | CLI `validate-env`, `ca-guide` (docs only); runtime profile `POST /api/runtime/profile` | Onboarding (UI17): explains the explicit proxy plus a user-installed CA. **Does not install anything.** Lite needs no model download. Shows the `ca-guide` commands to copy. |
| 2 | Check a package / download | `/api/software`, Tauri `software.check` | Web & Software search → Passport: identity, publisher, version, CVE applicability, `UNKNOWN` where evidence is missing. |
| 3 | See what my AI agent tried to do | `/api/agents`, `/api/tasks` (activity has only `decision`/`direction`/`category`/`q` filters; there is **no agent filter**) | AI Connections → Agents → task manifest (scope, resources, budget, state). |
| 4 | Approve a sensitive tool call **once** | `GET/POST /api/governance/approvals…/decide` | Approvals (Focus layout): action digest summary (tool, args, resource, destination, data class), **Approve once / Deny**. No "always". Mandatory prohibitions are displayed as non-overridable. |
| 5 | Check whether an MCP tool is trustworthy | `/api/governance/tool-passports` | Tools → Tool Trust Passport: 10 dimensions shown separately, **never collapsed into one score**. Schema-drift state is shown. |
| 6 | Debug latency or a missing decision | `/api/traces/{id}`, `/api/metrics/*`, `/api/logs` | Investigation trace tab; Runtime page (units and scope labelled). |
| 7 | Revoke a runaway task | `POST /api/tasks/{id}/revoke` (admin token) | Focus dialog: explains the effect and asks for the admin token in a masked field. The token is held in memory only (unchanged semantics). |

**UI GAP to close:** steps 4 and 5 (approvals, tool passports) on existing endpoints.

## 3. Security Admin: "Run a controlled pilot and review what matters" (preset: Admin)

| Step | Need | Supported capability | v3 behaviour |
|---|---|---|---|
| 1 | Morning triage | `/api/inbox`, `/api/overview` | Security Inbox first: grouped cases by severity and review status. Overview shows "needs attention" counts linking to the Inbox. |
| 2 | Review a case | `POST /api/inbox/{id}/review`, `/api/events/{id}` | Master–detail: what happened, why (reason codes, policy), evidence (IDs, knowledge revision if bound), outcome (dispatched / withheld / blocked), next action (Acknowledge / Report FP). |
| 3 | Test a policy change safely | `POST /api/simulator/run` (non-mutating) | Policies › Simulate: labelled "No network side effects; incomplete cases marked". |
| 4 | Govern agents and approvals | agents, tasks, approvals, passports | AI Connections. Advisory, gateway-mediated and unsupported (remote MCP) are visually distinct. |
| 5 | Manage knowledge packs / exposures | `/api/knowledge/packs`, `/packs/revoke`, `/exposures` | Knowledge › Sources & Packs: revoke behind a confirm dialog that states the scope. |
| 6 | Enterprise pilot status | `/api/enterprise/overview`, `/enterprise` | Settings › Enterprise pilot: read-only summary, labelled "Pilot-qualified library; not enforced in the proxy hot path" (`reports/FINAL_CAPABILITY_MATRIX.md`). |

**NOT SUPPORTED for this persona:** SSO/OIDC, multi-node clustering, organisation-wide policy push UI (signed bundles exist only as a library).

## 4. Intelligence Researcher: "Understand and improve the knowledge" (preset: Research)

| Step | Need | Supported capability | v3 behaviour |
|---|---|---|---|
| 1 | Explore entities and provenance | `/api/knowledge/graph` | Knowledge graph: search-first, focused neighbourhood (never everything at once), legend, verified vs temporal distinguished by line style and label, keyboard-accessible list alternative. |
| 2 | Test retrieval | `/api/knowledge/search`, `/adaptive` | Knowledge › Search: mode selector (exact / hybrid_graph / adaptive), results with source, revision, channels and score. |
| 3 | Assess a synthetic URL / body | `/api/lab/assess`, `/api/lab/trust-calc` | Lab tools, labelled "Sandbox: no network". |
| 4 | Check model and retrieval health | `/api/metrics/models`, `/retrieval`, supervisor | Runtime: real model IDs (`Qwen3.5-0.8B-Q4_0`, `multilingual-e5-small`), residency, invocation counts, including **0** when unused. |
| 5 | Review feedback | `/api/feedback`, `/feedback/{id}/review` | Knowledge › Feedback review (**UI GAP**, existing endpoints). |

## 5. Cross-journey requirements for v3
1. **Default preset = Personal** on fresh installs. Persist the chosen preset. Presets change presentation only (`frontend/src/workspace/presets.ts`).
2. **Plain-language reason mapping:** an i18n table keyed by reason code (EN and VI). The raw code stays visible as secondary monospace text. Unknown codes fall back to the raw code; nothing is invented.
3. **Every page reachable:** a mapping table from the 11 current pages to the v3 IA is required at G2 (no page silently dropped; the Lab tools move under Knowledge).
4. **Honest empty states:** "No approvals pending", "No tool passports reviewed yet", "Model not loaded (Lite profile)". Each says why and what action exists, if any.
5. **Fixes before polish:** P0-1/P0-2 field mapping; P0-3/P0-4 UI on existing endpoints; P0-5 verification on native.
