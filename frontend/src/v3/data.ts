// Shared data layer for all three directions: real endpoints only, normalised once, so A/B/C differ in design, not data.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { toMs } from "./time";
import { eventState, worstDecisionState, type StateInfo } from "./state";
import { eventDirection, reasonCodes } from "../lib/events";

// ---------- generic async hook ----------
/** Use `data ?? EMPTY` instead of `data || []`: a fresh [] each render makes memoised consumers (TanStack tables) re-render forever. */
export const EMPTY: never[] = [];
export interface Async<T> { data: T | null; error: string | null; loading: boolean; reload: () => void; /** Re-fetch now and resolve when the new data is in state (mutations await this). */ refresh: () => Promise<void>; }
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = [], intervalMs = 0): Async<T> {
  const [data, setData] = useState<T | null>(null); const [error, setError] = useState<string | null>(null); const [loading, setLoading] = useState(true); const [tick, setTick] = useState(0);
  const fnRef = useRef(fn); fnRef.current = fn;
  useEffect(() => {
    let alive = true; setLoading(true);
    fnRef.current().then((d) => { if (alive) { setData(d); setError(null); } }).catch((e) => { if (alive) setError(e?.message || String(e)); }).finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  useEffect(() => { if (!intervalMs) return; const id = window.setInterval(() => setTick((t) => t + 1), intervalMs); return () => window.clearInterval(id); }, [intervalMs]);
  const refresh = useCallback(async () => { try { const d = await fnRef.current(); setData(d); setError(null); } catch (e: any) { setError(e?.message || String(e)); } }, []);
  return { data, error, loading, reload: useCallback(() => setTick((t) => t + 1), []), refresh };
}

/** Backend error text "400 Bad Request: {\"detail\":\"CODE\"}" -> {status, detail}. */
export function parseApiError(e: unknown): { status: number | null; detail: string; raw: string } {
  const raw = (e as any)?.message ? String((e as any).message) : String(e);
  const m = raw.match(/^(\d{3})\b[^:]*:\s*(.*)$/s); let detail = raw;
  if (m) { try { const j = JSON.parse(m[2]); detail = typeof j?.detail === "string" ? j.detail : m[2]; } catch { detail = m[2]; } }
  return { status: m ? Number(m[1]) : null, detail, raw };
}

// ---------- connection ----------
export function useConnection(): { state: "checking" | "connected" | "unreachable"; retry: () => void } {
  const [state, setState] = useState<"checking" | "connected" | "unreachable">("checking"); const [tick, setTick] = useState(0);
  useEffect(() => { let alive = true; api.health().then((h) => { if (alive) setState(h?.status === "ok" ? "connected" : "unreachable"); }).catch(() => { if (alive) setState("unreachable"); }); return () => { alive = false; }; }, [tick]);
  useEffect(() => { const id = window.setInterval(() => setTick((t) => t + 1), 15000); return () => window.clearInterval(id); }, []);
  return { state, retry: () => { setState("checking"); setTick((t) => t + 1); } };
}

// ---------- events ----------
export interface NormEvent { raw: any; id: string; host: string; method: string; time: number; state: StateInfo; direction: "REQUEST" | "RESPONSE"; reasons: string[]; outcome: string | null; coverage: string | null; latencyMs: number; }
export function normEvent(ev: any): NormEvent {
  return { raw: ev, id: ev.event_id, host: ev.canonical_host || "—", method: ev.http_method || "", time: toMs(ev.timestamp), state: eventState(ev), direction: eventDirection(ev), reasons: reasonCodes(ev), outcome: ev.execution_outcome ?? null, coverage: ev.inspection_coverage ?? null, latencyMs: Number(ev.latency_ms || 0) };
}
export function useActivity(limit = 50, q = "", decision = "", intervalMs = 0): Async<NormEvent[]> {
  const a = useAsync(async () => { const r = await api.activity({ limit: String(limit), ...(q ? { q } : {}), ...(decision ? { decision } : {}) }); return (r.events || []).map(normEvent) as NormEvent[]; }, [limit, q, decision], intervalMs);
  return a;
}
export interface EventDetail { event: any; norm: NormEvent; trace: any | null; }
export function useEvent(eventId?: string): Async<EventDetail | null> {
  return useAsync(async () => { if (!eventId) return null; const d = await api.eventDetail(eventId); return d?.event ? ({ event: d.event, norm: normEvent(d.event), trace: d.trace ?? null } as EventDetail) : null; }, [eventId]);
}

// ---------- inbox ----------
export interface NormCase { raw: any; id: string; scope: string; worst: StateInfo; lastSeen: number; firstSeen: number; findings: string[]; outcomes: string[]; eventCount: number; review: string; epistemic: string; trustContext: string | null; nextStep: string; evidenceIds: string[]; policyVersion: string; timeline: any[]; }
export function normCase(c: any): NormCase {
  const tl: any[] = c.timeline || []; const ts = tl.map((t) => toMs(t.timestamp)).filter((n) => !Number.isNaN(n));
  return { raw: c, id: c.case_id, scope: c.destination_scope, worst: worstDecisionState(tl.flatMap((t) => [t.request_decision, t.response_decision])), lastSeen: ts.length ? Math.max(...ts) : NaN, firstSeen: ts.length ? Math.min(...ts) : NaN,
    findings: c.findings || [], outcomes: [...new Set<string>(c.execution_outcomes || [])], eventCount: (c.flow_ids || []).length, review: c.review_status || "unknown", epistemic: c.epistemic_label, trustContext: c.trust_context ?? null,
    nextStep: c.safe_next_step || "", evidenceIds: c.verified_evidence_ids || [], policyVersion: c.policy_version || "", timeline: tl };
}
export function useInbox() {
  const a = useAsync(async () => { const r = await api.inbox(); return ((r.cases || []) as any[]).map(normCase).sort((x, y) => (y.lastSeen || 0) - (x.lastSeen || 0)); }, []);
  const review = useCallback(async (caseId: string, status: "pending-review" | "resolved" | "rejected") => { await api.inboxReview(caseId, status); await a.refresh(); }, [a]);
  /** "Dismiss as false positive": records feedback (real FALSE_POSITIVE type) then marks the case rejected. Policy is unchanged. */
  const dismiss = useCallback(async (c: NormCase, reason: string) => {
    await api.submitFeedback({ feedback_type: "FALSE_POSITIVE", target_scope: c.scope, reason, entity_id: c.id });
    await api.inboxReview(c.id, "rejected"); await a.refresh();
  }, [a]);
  return { ...a, review, dismiss };
}

// ---------- governance / AI connections ----------
export interface NormApproval { raw: any; id: string; status: string; consumed: boolean; mandatoryProhibition: boolean; expiresAt: number; createdAt: number; evidenceIds: string[]; }
export function normApproval(a: any): NormApproval {
  let ev: string[] = []; try { ev = JSON.parse(a.evidence_ids_json || "[]"); } catch { ev = []; }
  return { raw: a, id: a.approval_id, status: a.status, consumed: !!a.consumed, mandatoryProhibition: !!a.mandatory_prohibition, expiresAt: toMs(a.expires_at), createdAt: toMs(a.created_at), evidenceIds: ev };
}
export function useApprovals() {
  const a = useAsync(async () => { const r = await api.governanceApprovals(); return ((r.approvals || []) as any[]).map(normApproval).sort((x, y) => y.createdAt - x.createdAt); }, [], 20000);
  /** decision: APPROVE_ONCE | DENY | REVOKE. The admin token lives in component memory only. There is no "always" option. */
  const decide = useCallback(async (id: string, decision: "APPROVE_ONCE" | "DENY" | "REVOKE", token: string) => {
    try { await api.decideApproval(id, decision, token || undefined); await a.refresh(); return { ok: true as const }; }
    catch (e) { const pe = parseApiError(e); return { ok: false as const, status: pe.status, detail: pe.detail }; }
  }, [a]);
  return { ...a, decide };
}
/** NOTE: /api/governance/tool-passports currently returns ONE hard-coded sample passport (mira/dashboard/app.py `governance_tool_passports`), so it is always labelled "Sample data". */
export function useToolPassports(): Async<{ passports: any[]; isSample: true }> {
  return useAsync(async () => { const r = await api.toolPassports(); return { passports: (r.passports || []) as any[], isSample: true as const }; }, []);
}
export function useAgents(): Async<any[]> { return useAsync(async () => ((await api.agents()).agents || []) as any[], []); }
export function useTasks() {
  const a = useAsync(async () => ((await api.tasks()).tasks || []) as any[], []);
  const revoke = useCallback(async (taskId: string, reason: string, token: string) => {
    try { await api.revokeTask(taskId, reason, token || undefined); await a.refresh(); return { ok: true as const }; } catch (e) { const pe = parseApiError(e); return { ok: false as const, status: pe.status, detail: pe.detail }; }
  }, [a]);
  return { ...a, revoke };
}

// ---------- overview ----------
export interface Coverage { proxy: { reported: true; active: boolean; eventsInWindow: number; lastEvent: number }; browser: { reported: false }; mcp: { reported: false; passports: number }; enforcingSurfaces: number; unsupportedCount: number; }
export function deriveCoverage(healthOk: boolean, events: NormEvent[], passports: number, unsupportedCount: number, windowMs: number, now = Date.now()): Coverage {
  const inWin = events.filter((e) => !Number.isNaN(e.time) && now - e.time <= windowMs); const last = events.reduce((m, e) => (Number.isNaN(e.time) ? m : Math.max(m, e.time)), 0);
  const active = healthOk && inWin.length >= 1;
  return { proxy: { reported: true, active, eventsInWindow: inWin.length, lastEvent: last }, browser: { reported: false }, mcp: { reported: false, passports }, enforcingSurfaces: active ? 1 : 0, unsupportedCount };
}
export type RangeKey = "1h" | "24h" | "7d";
export const RANGE_MS: Record<RangeKey, number> = { "1h": 3600e3, "24h": 86400e3, "7d": 7 * 86400e3 };
export function useOverview(range: RangeKey = "24h") {
  return useAsync(async () => {
    const [health, ov, kh, sup, act, inbox, appr, tp] = await Promise.allSettled([api.health(), api.overview(), api.knowledgeHealth(), api.runtimeSupervisor(), api.activity({ limit: "200" }), api.inbox(), api.governanceApprovals(), api.toolPassports()]);
    const ok = <T,>(r: PromiseSettledResult<T>): T | null => (r.status === "fulfilled" ? r.value : null);
    const events = ((ok(act) as any)?.events || []).map(normEvent) as NormEvent[];
    const cases = (((ok(inbox) as any)?.cases || []) as any[]).map(normCase);
    const approvals = (((ok(appr) as any)?.approvals || []) as any[]).map(normApproval);
    const metrics = (ok(ov) as any)?.metrics ?? null;
    const healthOk = (ok(health) as any)?.status === "ok";
    return { healthOk, metrics, derived: (ok(ov) as any)?.derived ?? null, knowledge: ok(kh) as any, supervisor: ok(sup) as any, events, cases, approvals,
      coverage: deriveCoverage(healthOk, events, (((ok(tp) as any)?.passports) || []).length, metrics?.unsupported_count ?? 0, RANGE_MS[range]),
      failed: { overview: !ok(ov), knowledge: !ok(kh), activity: !ok(act), inbox: !ok(inbox), approvals: !ok(appr) } };
  }, [range], 30000);
}

/** Recent hosts for the command palette. */
export function recentHosts(events: NormEvent[], max = 8): string[] { return [...new Set(events.map((e) => e.host))].slice(0, max); }
export function useRecentHosts(): string[] { const a = useActivity(60); return useMemo(() => recentHosts(a.data || []), [a.data]); }
