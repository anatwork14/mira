// Single source of truth for reading a security event as returned by /api/activity and /api/events/{id}.
// The API carries request_decision / response_decision / reason_codes / safe_resolution (there is no `decision`, `reason`
// or `direction` field). Activity already used these; Investigation and Platform Control read non-existent fields (UI00 P0-1/P0-2).
export interface SecurityEventLike {
  request_decision?: string | null;
  response_decision?: string | null;
  reason_codes?: string[] | null;
  matched_rule_ids?: string[] | null;
  safe_resolution?: string | null;
  execution_outcome?: string | null;
  [key: string]: unknown;
}

/** Decision shown for the event: the response-phase decision when one exists, otherwise the request decision. */
export function effectiveDecision(ev: SecurityEventLike | null | undefined): string {
  return (ev?.response_decision || ev?.request_decision || "UNKNOWN") as string;
}

/** Which phase the effective decision belongs to. */
export function eventDirection(ev: SecurityEventLike | null | undefined): "RESPONSE" | "REQUEST" {
  return ev?.response_decision ? "RESPONSE" : "REQUEST";
}

export function reasonCodes(ev: SecurityEventLike | null | undefined): string[] {
  return Array.isArray(ev?.reason_codes) ? (ev!.reason_codes as string[]) : [];
}

export function matchedRuleIds(ev: SecurityEventLike | null | undefined): string[] {
  return Array.isArray(ev?.matched_rule_ids) ? (ev!.matched_rule_ids as string[]) : [];
}
