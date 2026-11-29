import React, { useEffect, useMemo, useState } from "react";
import "./strings";
import type { InboxPageProps } from "../types";
import { t3, outcomeText, reasonText } from "../i18n";
import { useInbox, type NormCase } from "../data";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, ErrorState, Loading, useToast } from "../components/Feedback";
import { epistemicState, reviewState, trustState, decisionState } from "../state";
import { absoluteTime, clockTime, relativeTime } from "../time";
import { PageHeader } from "./PageHeader";
import { orderFindings } from "./util";

type Status = "pending-review" | "resolved" | "rejected" | "unknown";
const COLS: Status[] = ["pending-review", "resolved", "rejected"];
const COL_KEY: Record<Status, string> = { "pending-review": "pending", resolved: "resolved", rejected: "rejected", unknown: "unknown" };

export default function InboxC({ navigate, locale, caseId }: InboxPageProps) {
  const T = (k: string, v?: Record<string, string | number>) => t3(locale, k, v);
  const inbox = useInbox(); const toast = useToast();
  const [overrides, setOverrides] = useState<Record<string, Status>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(caseId ?? null);
  useEffect(() => { if (caseId) setOpenId(caseId); }, [caseId]);

  const cases = inbox.data ?? [];
  const statusOf = (c: NormCase): Status => (overrides[c.id] ?? (c.review as Status));
  const hasUnknown = cases.some((c) => statusOf(c) === "unknown");
  const columns: Status[] = hasUnknown ? [...COLS, "unknown"] : COLS;
  const grouped = useMemo(() => { const g: Record<Status, NormCase[]> = { "pending-review": [], resolved: [], rejected: [], unknown: [] }; for (const c of cases) { const s = statusOf(c); (g[s] ?? g.unknown).push(c); } return g; }, [cases, overrides]); // eslint-disable-line react-hooks/exhaustive-deps
  const open = cases.find((c) => c.id === openId) ?? null;

  /** Optimistic move; the real call decides. On failure the case goes back and an error toast is shown. */
  const act = async (c: NormCase, to: Status) => {
    setBusy(c.id); setOverrides((o) => ({ ...o, [c.id]: to }));
    try {
      if (to === "rejected") await inbox.dismiss(c, T("c.inbox.dismissReason")); else await inbox.review(c.id, to as "pending-review" | "resolved");
      toast.push(T("c.inbox.toast.recorded"), "ok");
    } catch { toast.push(T("c.inbox.toast.failed"), "error"); setOverrides((o) => { const { [c.id]: _x, ...rest } = o; return rest; }); }   // rollback
    finally { setBusy(null); }
  };
  // On success the override stays until the reloaded list arrives, so the tile does not flicker back.
  useEffect(() => { setOverrides({}); }, [inbox.data]);
  const toggle = (c: NormCase) => { const next = openId === c.id ? null : c.id; setOpenId(next); navigate({ page: "inbox", caseId: next ?? undefined }); };

  return (
    <>
      <PageHeader title={T("c.inbox.title")} lead={T("c.inbox.lead")} />
      {inbox.loading && !inbox.data && <Loading rows={4} />}
      {inbox.error && !inbox.data && <ErrorState message={inbox.error} onRetry={inbox.reload} />}
      {inbox.data && (
        <div className="c-storywrap">
          {open && <Story c={open} locale={locale} onClose={() => toggle(open)} />}
          <div className="c-board">
            {columns.map((st) => (
              <section key={st} className="c-col" aria-labelledby={`col-${st}`} data-status={st}>
                <header className="c-col__head"><div className="c-col__title"><h2 id={`col-${st}`} className="t-section-title">{T(`c.inbox.col.${COL_KEY[st]}`)}</h2><span className="t-label v3-muted" aria-label={`${grouped[st].length}`}>{grouped[st].length}</span></div>
                  <p className="t-caption v3-muted">{T(`c.inbox.col.${COL_KEY[st]}.d`)}</p></header>
                {grouped[st].length === 0 && <p className="t-body-small v3-muted">{T("c.inbox.empty")}</p>}
                {grouped[st].map((c) => (
                  <article key={c.id} className="c-tile" data-open={openId === c.id} aria-busy={busy === c.id}>
                    <div className="c-tile__meta"><StatusBadge info={c.worst} /><span className="t-caption v3-muted">{T(epistemicState(c.epistemic).labelKey)}</span></div>
                    <h3 className="t-subsection v3-mono c-tile__scope">{c.scope}</h3>
                    <p className="t-body-small v3-secondary c-tile__finding">{c.findings[0] ? reasonText(locale, orderFindings(c.findings)[0]) : T("c.inbox.noFinding")}{c.findings.length > 1 && <span className="v3-muted"> {T("c.inbox.more", { n: c.findings.length - 1 })}</span>}</p>
                    <p className="t-caption v3-muted">{T(c.eventCount === 1 ? "c.inbox.footer.one" : "c.inbox.footer.many", { n: c.eventCount, time: relativeTime(locale, c.lastSeen) })}</p>
                    <div className="c-tile__actions">
                      {st === "pending-review" ? (<>
                        <button type="button" className="v3-btn" disabled={busy === c.id} onClick={() => act(c, "resolved")}>{T("c.inbox.resolve")}</button>
                        <button type="button" className="v3-btn" disabled={busy === c.id} onClick={() => act(c, "rejected")}>{T("c.inbox.dismiss")}</button></>)
                        : <button type="button" className="v3-btn" disabled={busy === c.id} onClick={() => act(c, "pending-review")}>{T("c.inbox.reopen")}</button>}
                      <button type="button" className="c-disclose" aria-expanded={openId === c.id} onClick={() => toggle(c)}>{openId === c.id ? T("c.inbox.hideStory") : T("c.inbox.story")}</button>
                    </div>
                  </article>))}
              </section>))}
          </div>
        </div>)}
    </>
  );
}

/** Story layout for one case (timeline, why, evidence, policy, next step). Shared structure with the Investigation steps, no drawer. */
function Story({ c, locale, onClose }: { c: NormCase; locale: InboxPageProps["locale"]; onClose: () => void }) {
  const T = (k: string, v?: Record<string, string | number>) => t3(locale, k, v);
  const trust = c.trustContext ? trustState(c.trustContext) : null;
  return (
    <section className="c-story" aria-label={`${T("c.inbox.story")}: ${c.scope}`}>
      <div className="c-tile__meta" style={{ justifyContent: "space-between" }}>
        <div className="c-tile__meta"><StatusBadge info={c.worst} /><StatusBadge info={reviewState(c.review)} /><h2 className="t-section-title v3-mono">{c.scope}</h2></div>
        <button type="button" className="v3-btn" onClick={onClose}>{T("c.inbox.hideStory")}</button></div>
      <div className="c-story__cols">
        <div className="c-stack"><h3 className="t-subsection">{T("c.story.when")}</h3>
          <ol className="c-timeline">{c.timeline.map((e, i) => { const dec = decisionState(e.response_decision ?? e.request_decision); return (
            <li key={`${e.flow_id}-${i}`}><span className="v3-mono v3-muted" title={absoluteTime(locale, e.timestamp)}>{clockTime(e.timestamp)}</span><StatusBadge info={dec} />
              <span className="t-body-small">{e.method} · {outcomeText(locale, e.outcome)}{(e.reasons || []).length > 0 && <span className="v3-muted"> · {(e.reasons as string[]).map((r) => reasonText(locale, r)).join("; ")}</span>}</span></li>); })}</ol></div>
        <div className="c-stack">
          <h3 className="t-subsection">{T("c.story.why")}</h3>
          <ul className="c-reasons t-body-small">{c.findings.length ? orderFindings(c.findings).map((f) => <li key={f}>{reasonText(locale, f)} <span className="v3-mono v3-muted">{f}</span></li>) : <li>{T("c.inbox.noFinding")}</li>}</ul>
          {trust && <p className="t-body-small"><span className="v3-muted">{T("c.story.trust")}: </span><StatusBadge info={trust} /></p>}
          <h3 className="t-subsection">{T("c.story.evidence")}</h3>
          <p className="t-body-small v3-secondary">{c.evidenceIds.length ? c.evidenceIds.join(", ") : T("c.story.noEvidence")}</p>
          <h3 className="t-subsection">{T("c.story.policy")}</h3><p className="t-body-small v3-secondary">{T("c.story.policyVersion", { v: c.policyVersion || "—" })}</p>
          <h3 className="t-subsection">{T("c.story.next")}</h3><p className="t-body-small v3-secondary">{c.nextStep || T("c.story.noNext")}</p></div>
      </div>
    </section>);
}
void EmptyState;
