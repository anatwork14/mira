import test from "node:test";
import assert from "node:assert/strict";
import { assessOrigin, applyDnrSnapshot, preflightUrl } from "../dist/background.js";

test("rejects non-http schemes as unsupported", async () => {
  const res = await assessOrigin("chrome://settings");
  assert.equal(res.status, "unsupported");
  assert.equal(res.trustStatus, "UNSUPPORTED");
});

test("reports disconnected gracefully when chrome.runtime is absent", async () => {
  const res = await assessOrigin("https://target.local");
  assert.equal(res.status, "disconnected");
  assert.equal(res.trustStatus, "DISCONNECTED");
});

test("enforces anti-rollback and stale-rule detection on DNR snapshots", async () => {
  const ok = await applyDnrSnapshot(
    {
      schema_version: "1.0.0",
      policy_revision: 5,
      rule_ids: [1],
      content_hash: "abc",
      expires_at_epoch: 9999999999,
      rules: [{ id: 1, priority: 10, action: { type: "block" }, condition: { urlFilter: "||blocked.target.local^" } }],
    },
    1000
  );
  assert.equal(ok.activeRevision, 5);
  assert.equal(ok.staleOrUnavailable, false);

  const rollback = await applyDnrSnapshot(
    { schema_version: "1.0.0", policy_revision: 3, rule_ids: [1], content_hash: "abc", expires_at_epoch: 9999999999, rules: [] },
    1000
  );
  assert.match(rollback.lastError, /ROLLBACK_REJECTED/);

  const expired = await applyDnrSnapshot(
    { schema_version: "1.0.0", policy_revision: 6, rule_ids: [1], content_hash: "abc", expires_at_epoch: 500, rules: [] },
    1000
  );
  assert.equal(expired.staleOrUnavailable, true);
  assert.equal(expired.lastError, "STALE_RULESET_EXPIRED");
});
