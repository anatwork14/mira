import { describe, it, expect } from "vitest";
import { effectiveDecision, eventDirection, matchedRuleIds, reasonCodes } from "./events";

// Shapes copied from real /api/activity and /api/events/{id} responses of the lab (synthetic traffic).
const denyRequest = { request_decision: "DENY", response_decision: null, execution_outcome: "BLOCKED_BEFORE_UPSTREAM", reason_codes: ["DENY_SECRET_EXPOSURE_OUTBOUND"], matched_rule_ids: ["SEC_AWS_ACCESS_KEY"] };
const allowResponse = { request_decision: "ALLOW", response_decision: "ALLOW", execution_outcome: "DELIVERED_TO_CLIENT", reason_codes: ["ALLOW_DETERMINISTIC_CLEAN"] };

describe("event field helpers", () => {
  it("reads request_decision for a blocked request (not the non-existent `decision` field)", () => {
    expect(effectiveDecision(denyRequest)).toBe("DENY");
    expect(eventDirection(denyRequest)).toBe("REQUEST");
  });
  it("prefers the response-phase decision when present", () => {
    expect(effectiveDecision(allowResponse)).toBe("ALLOW");
    expect(eventDirection(allowResponse)).toBe("RESPONSE");
    expect(effectiveDecision({ request_decision: "ALLOW", response_decision: "DENY" })).toBe("DENY");
  });
  it("falls back to UNKNOWN only when no decision exists", () => {
    expect(effectiveDecision({})).toBe("UNKNOWN");
    expect(effectiveDecision(null)).toBe("UNKNOWN");
    expect(effectiveDecision(undefined)).toBe("UNKNOWN");
  });
  it("returns reason codes and matched rules as arrays", () => {
    expect(reasonCodes(denyRequest)).toEqual(["DENY_SECRET_EXPOSURE_OUTBOUND"]);
    expect(matchedRuleIds(denyRequest)).toEqual(["SEC_AWS_ACCESS_KEY"]);
    expect(reasonCodes({})).toEqual([]);
    expect(reasonCodes({ reason_codes: null })).toEqual([]);
  });
  it("ignores legacy/wrong fields so a mapping regression cannot hide behind them", () => {
    expect(effectiveDecision({ decision: "DENY", final_action: "DENY" } as any)).toBe("UNKNOWN");
  });
});
