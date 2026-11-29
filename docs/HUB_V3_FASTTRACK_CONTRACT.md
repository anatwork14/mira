# Hub V3 Fast-Track Contract (Opus, 2026-11-29 16:50; supersedes WORK_PACKAGES/K0)

**Ownership:** the FASTTRACK.md table is confirmed, with two corrections:
1. `frontend/src/v3/A/strings.ts` and `frontend/src/v3/i18n.ts` are append-only, inside your own marked block. **Worker A owns everything else in both files**, including any existing keys that need changes.
2. `frontend/src/v3/data.ts` is read-only for B and C. If you need a field mapping fixed, ask Worker A, or map it locally inside your page file. B and C must not create new shared files.

**Global rules (all workers):**
- Porcelain tokens only.
- Status is always shown as icon + word + colour.
- The accent colour is never used for a security state.
- No `text-[10px]/[11px]`, no uppercase labels.
- Sample data must be labelled "Sample data".
- Fields no API reports are shown as "Not reported to the Hub".

## Must-fix by page, ordered by visual impact

**Worker A: shell and global (applies to every page)**
1. Porcelain is the default, with no `?proto` needed. Remove the A/B/C switch and the "Hub 3 · A" label.
2. Legacy pages render inside the new shell using the tokens:
   - remove the hard-coded dark backgrounds (for example the graph `#070d19`);
   - use 13–15 px Be Vietnam Pro type;
   - convert legacy card borders to hairlines;
   - remove internal ticket IDs in headings ("(B13)", "(UI12)", …).
3. List pages may extend to 1440 px; reading pages stay at 1120 px. This fixes the large empty canvas at 1440.
4. One connection indicator. Never show "E5 DEGRADED / KB rev 0" when the core is unreachable.

**Worker B: Overview**
1. Coverage section: end it with the bulleted "Not covered" list (QUIC/HTTP3, pinned TLS, WebSockets, non-HTTP, remote MCP), followed by "The Hub has no report from Browser Guard or the MCP Gateway."
2. Needs attention: sort DENY first, then HOLD, then the rest. For non-blocked cases, lead with the epistemic label (for example "Observation"), not a green "Allowed".
3. Recent decisions: write each one as a plain sentence, using `reason_codes` mapped to plain language.
4. Totals: one text line built from `overview.metrics.*`. No cards. No chart with fewer than 6 points.

**Worker B: Security Inbox**
1. Triage table with a sticky header. Columns: State · Destination · Finding · Label · Last seen.
2. Below 1200 px, move Outcome and Events into the drawer, so the row never wraps.
3. Drawer sections, shown separately and in this order: Observed (timeline) → Assessment (trust/epistemic) → Decision → Dispatch/Execution (outcome text) → Next step.
4. Actions use the real enum values: `resolved`, `rejected` (after the feedback call), and `pending-review`.

**Worker C: Investigation**
1. Replace the long definition list with the 5-step decision timeline: Observed → Assessed → Decided → Dispatched → Coverage. Add stage spans when a trace exists.
2. Put the effective-decision badge (28 px) above the timeline. Show request and response decisions separately.
3. Evidence section: show the IDs, or "No verified evidence; decided by deterministic policy".
4. Enforcement receipt: outcome text, status code and latency, for example "Stopped before sending".

**Worker C: AI Connections**
1. Show a mediation legend with three items: Gateway-mediated, Advisory, Not supported.
2. Approvals: Approve once / Deny / Revoke only. When mandatory prohibition applies, the Approve button is not rendered. Include the copy "There is no 'always allow'". The admin token is held in memory only.
3. Design an empty approvals state as the default, because the lab dashboard keeps governance in memory.
4. Tools: show the 10 passport dimensions with the "Sample data" label. Tasks: show limits only, labelled "usage not reported".

**Out of scope:** backend, CSP or Tauri changes. The native fetch issue (P0-5) stays a known limitation in the handoff.
