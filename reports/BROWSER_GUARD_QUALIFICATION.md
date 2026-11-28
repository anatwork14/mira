# Browser Guard Qualification (B03, B04)

**Extension:** `extension/` (Chromium MV3 TypeScript + `declarativeNetRequest` + Native Messaging)  
**Verification:** `extension/tests/extension.test.mjs` (`3/3 PASSED`) + real Chromium (`channel: "chromium"`) E2E in `scripts/qualify_milestone_b.py`

## Results
- **DNR Snapshot Activation & Reconciliation:** `activeRevision=10`, `rulesConfigured=1`, `rulesInstalled=1`, `rulesApplicable=1`, `staleOrUnavailable=false`.
- **Target-Side Counter Proof:** Local synthetic HTTP target (`127.0.0.1:<port>`) recorded `allowed=1` (`HTTP 200`) and **`blocked=0`** (prohibited `/blocked` navigation stopped by Chromium `declarativeNetRequest` before reaching target).
- **Anti-Rollback & Stale-Rule Checks:** Rejects `policy_revision < activeRevision` (`ROLLBACK_REJECTED`) and flags `expires_at_epoch <= now` as `STALE_RULESET_EXPIRED`.
- **Limitations:** MV3 DNR does not inspect encrypted bodies or non-HTTP schemes (`chrome://`), and rules exceeding host permissions remain unenforced.
