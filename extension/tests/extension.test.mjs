import test from "node:test";
import assert from "node:assert/strict";
import { assessOrigin } from "../dist/background.js";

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
