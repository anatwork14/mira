// Single mapping from raw API values to the v3 security-state system (spec §0.3). Pure functions: no React, no fetching.
// A state is carried by shape + icon + word; colour is a third channel. Never invents a state the API did not report.
import type { Locale, StateId } from "./types";
import { t3 } from "./i18n";
import { effectiveDecision as effDecisionRaw, eventDirection } from "../lib/events";

export type IconName = "CircleCheck" | "CirclePause" | "OctagonX" | "CircleHelp" | "TriangleAlert" | "Ban" | "Info" | "CircleSlash";
export interface StateInfo { state: StateId; labelKey: string; icon: IconName; }

export const STATE_ICON: Record<StateId, IconName> = {
  allow: "CircleCheck", hold: "CirclePause", deny: "OctagonX", unknown: "CircleHelp", degraded: "TriangleAlert", unsupported: "Ban", info: "Info", neutral: "CircleSlash",
};
const mk = (state: StateId, labelKey: string, icon?: IconName): StateInfo => ({ state, labelKey, icon: icon ?? STATE_ICON[state] });

/** request_decision / response_decision value. */
export function decisionState(raw?: string | null): StateInfo {
  switch (raw) {
    case "ALLOW": return mk("allow", "state.allow");
    case "WARN": return mk("hold", "state.hold_warn");
    case "DENY": return mk("deny", "state.deny");
    default: return mk("unknown", "state.unknown");
  }
}
/** Effective decision of an event = response_decision ?? request_decision (matches Activity; fixes UI00 P0-1/P0-2). */
export function eventState(ev: { request_decision?: string | null; response_decision?: string | null }): StateInfo {
  const d = effDecisionRaw(ev); return decisionState(d === "UNKNOWN" ? null : d);
}
export { eventDirection };

/** execution_outcome: shown as outcome TEXT. Only fail-closed and unsupported pass-through map to a state. */
export function outcomeState(raw?: string | null): StateInfo | null {
  if (raw === "ERROR_FAIL_CLOSED") return mk("degraded", "outcome.ERROR_FAIL_CLOSED");
  if (raw === "PASSTHROUGH_UNSUPPORTED") return mk("unsupported", "outcome.PASSTHROUGH_UNSUPPORTED");
  return null;
}
/** inspection_coverage: fully inspected shows no badge. */
export function coverageState(raw?: string | null): StateInfo | null {
  switch (raw) {
    case "INSPECTED": return null;
    case "PARTIALLY_INSPECTED": return mk("info", "coverage.PARTIALLY_INSPECTED");
    case "METADATA_ONLY": return mk("info", "coverage.METADATA_ONLY");
    case "NOT_INSPECTED": case "UNSUPPORTED": return mk("unsupported", "coverage.NOT_INSPECTED");
    default: return null;
  }
}
/** /api/trust status. HIGH_CONCERN is a trust signal (DENY palette, warning icon), not a block. Never "Safe". */
export function trustState(status?: string | null, changeReason?: string | null): StateInfo {
  switch (status) {
    case "UNKNOWN": return mk("unknown", changeReason === "insufficient_evidence" ? "state.unknown_insufficient" : "trust.UNKNOWN");
    case "STALE": return mk("unknown", "trust.STALE");
    case "REVIEW": return mk("hold", "trust.REVIEW");
    case "HIGH_CONCERN": return mk("deny", "trust.HIGH_CONCERN", "TriangleAlert");
    case "OVERRIDDEN_MALICIOUS": return mk("deny", "trust.OVERRIDDEN_MALICIOUS");
    case "HIGHER_OBSERVED_TRUST": return mk("allow", "trust.HIGHER_OBSERVED_TRUST");
    default: return mk("unknown", "trust.UNKNOWN");
  }
}
export function taskState(raw?: string | null): StateInfo {
  switch (raw) {
    case "ACTIVE": return mk("allow", "task.ACTIVE");
    case "CREATED": return mk("info", "task.CREATED");
    case "COMPLETED": return mk("info", "task.COMPLETED");
    case "REVOKED": return mk("neutral", "task.REVOKED");
    case "EXPIRED": return mk("neutral", "task.EXPIRED");
    case "FAILED": return mk("degraded", "task.FAILED");
    default: return mk("unknown", "state.unknown");
  }
}
export function approvalState(status?: string | null, consumed?: number | boolean | null): StateInfo {
  switch (status) {
    case "PENDING": return mk("hold", "approval.PENDING");
    case "APPROVED_ONCE": return mk("allow", consumed ? "approval.APPROVED_ONCE_USED" : "approval.APPROVED_ONCE");
    case "DENIED": return mk("deny", "approval.DENIED");
    case "REVOKED": return mk("neutral", "approval.REVOKED");
    case "EXPIRED": return mk("neutral", "approval.EXPIRED");
    default: return mk("unknown", "state.unknown");
  }
}
export function reviewState(status?: string | null): StateInfo {
  switch (status) {
    case "pending-review": return mk("hold", "review.pending-review");
    case "resolved": return mk("allow", "review.resolved");
    case "rejected": return mk("neutral", "review.rejected");
    default: return mk("unknown", "review.unknown");
  }
}
export function epistemicState(label?: string | null): StateInfo {
  switch (label) {
    case "OBSERVATION": return mk("info", "epistemic.OBSERVATION");
    case "SUSPICION": return mk("hold", "epistemic.SUSPICION");
    case "POLICY_VIOLATION": return mk("deny", "epistemic.POLICY_VIOLATION");
    case "VERIFIED_EVIDENCE": return mk("deny", "epistemic.VERIFIED_EVIDENCE");
    case "CONFIRMED_INCIDENT": return mk("deny", "epistemic.CONFIRMED_INCIDENT");
    default: return mk("unknown", "state.unknown");
  }
}
/** /api/runtime/supervisor models.*.state. READY = loaded (INFO); otherwise Lite is expected, else DEGRADED. */
export function modelState(state?: string | null, profile?: string | null): StateInfo {
  if (state === "READY") return mk("info", "model.loaded");
  if (profile === "lite") return mk("info", "model.not_loaded_lite");
  return mk("degraded", "model.not_loaded");
}
export function connectionState(c: "checking" | "connected" | "unreachable"): StateInfo {
  if (c === "connected") return mk("info", "conn.connected");
  if (c === "unreachable") return mk("degraded", "conn.unreachable");
  return mk("unknown", "conn.checking");
}

export const SEVERITY: Record<StateId, number> = { deny: 5, degraded: 4, hold: 3, unknown: 2, unsupported: 1, info: 0, allow: 0, neutral: 0 };
/** Worst state among raw decisions (DENY > WARN/HOLD > ALLOW). */
export function worstDecisionState(raws: Array<string | null | undefined>): StateInfo {
  let best: StateInfo = decisionState(null);
  let sev = -1;
  for (const r of raws) { if (!r) continue; const s = decisionState(r); const v = s.state === "allow" ? 0.5 : SEVERITY[s.state]; if (v > sev) { sev = v; best = s; } }
  return best;
}
export function labelFor(locale: Locale, s: StateInfo): string { return t3(locale, s.labelKey); }
