import React, { useMemo, useState } from "react";
import type { InboxPageProps } from "../types";
import { useInbox, parseApiError, type NormCase } from "../data";
import { useT, useV3 } from "../context";
import { StatusBadge } from "../components/StatusBadge";
import { Drawer } from "../components/Drawer";
import { EmptyState, ErrorState, Loading, useToast } from "../components/Feedback";
import { epistemicState, reviewState, trustState, decisionState, SEVERITY } from "../state";
import "./strings.B";
import { outcomeText, reasonText } from "../i18n";
import { clockTime, formatNum } from "../time";
import { Dl, Field, PageHeader, Pager, paginate, Section, sortFindings, useTime } from "./parts";

type Tab = "pending-review" | "resolved" | "rejected" | "all";
type Sort = "recent" | "severity";
// Component-local styles (own class prefix `ib-`, semantic tokens only) so this page does not depend on a.css edits.
const IB_CSS = `.ib-wrap{overflow-x:auto;margin-top:var(--space-3)}
.ib-table{width:100%;border-collapse:collapse;min-width:860px}
.ib-table th{text-align:left;padding:var(--space-2) var(--space-3);border-bottom:1px solid var(--color-border-control);color:var(--color-text-muted);font-weight:500}
.ib-table td{padding:var(--space-3);border-bottom:1px solid var(--color-border);vertical-align:top}
.ib-table tbody tr{cursor:pointer}.ib-table tbody tr:hover{background:var(--color-hover)}.ib-table tbody tr[data-selected="true"]{background:var(--color-selected)}
.ib-open{all:unset;cursor:pointer;display:block;font-family:var(--font-mono);font-size:var(--fs-body);font-weight:500;color:var(--color-text-1)}
.ib-open:focus-visible{outline:2px solid var(--color-focus);outline-offset:2px;border-radius:4px}
.ib-sort{display:flex;align-items:center;gap:var(--space-2);margin-top:var(--space-3)}`;
const OUT_ORDER = ["BLOCKED_BEFORE_UPSTREAM", "ERROR_FAIL_CLOSED", "WITHHELD_FROM_CLIENT", "HELD_WARN", "PASSTHROUGH_UNSUPPORTED", "FORWARDED", "DELIVERED_TO_CLIENT"];
const STOPPED = ["BLOCKED_BEFORE_UPSTREAM"]; const SENT = ["FORWARDED", "DELIVERED_TO_CLIENT"];
/** Per-outcome counts from the case timeline (falls back to the case's outcome set); ordered most-restrictive first. Nothing is dropped. */
function outcomeCounts(c: NormCase): [string, number][] {
  const m = new Map<string, number>();
  for (const x of c.timeline) if (x.outcome) m.set(x.outcome, (m.get(x.outcome) || 0) + 1);
  for (const o of c.outcomes) if (!m.has(o)) m.set(o, 0);
  return [...m.entries()].sort((a, b) => (OUT_ORDER.indexOf(a[0]) + 100) % 100 - (OUT_ORDER.indexOf(b[0]) + 100) % 100);
}
function mixedLabel(t: (k: string, v?: any) => string, oc: [string, number][]): string | null {
  const stop = oc.filter(([o]) => STOPPED.includes(o)).reduce((a, [, n]) => a + n, 0);
  const cnt = (k: string) => oc.find(([o]) => o === k)?.[1] || 0; const sent = cnt("DELIVERED_TO_CLIENT") || cnt("FORWARDED");
  return stop > 0 && sent > 0 ? t("a.inb.mixed", { stop, sent }) : null;
}
const TABS: Tab[] = ["pending-review", "resolved", "rejected", "all"];

/** Security Inbox (spec A.5): underline tabs with counts, 64 px hairline rows, 25/page, 520 px drawer, real ReviewStatus actions. */
export default function InboxA({ caseId, navigate }: InboxPageProps) {
  const t = useT(); const { locale } = useV3(); const { rel } = useTime(); const toast = useToast();
  const inbox = useInbox(); const [tab, setTab] = useState<Tab>("pending-review"); const [page, setPage] = useState(1); const [sort, setSort] = useState<Sort>("recent");
  const cases = inbox.data || [];
  const counts = useMemo(() => ({ "pending-review": cases.filter((c) => c.review === "pending-review").length, resolved: cases.filter((c) => c.review === "resolved").length, rejected: cases.filter((c) => c.review === "rejected").length, all: cases.length }), [cases]);
  const filtered = tab === "all" ? cases : cases.filter((c) => c.review === tab);
  const list = useMemo(() => [...filtered].sort((a, b) => sort === "severity" ? SEVERITY[b.worst.state] - SEVERITY[a.worst.state] || (b.lastSeen || 0) - (a.lastSeen || 0) : (b.lastSeen || 0) - (a.lastSeen || 0)), [filtered, sort]);
  const pg = paginate(list, page);
  const emptyKey = tab === "pending-review" ? "pending" : tab === "resolved" ? "resolved" : tab === "rejected" ? "rejected" : "all";
  const selected = caseId ? cases.find((c) => c.id === caseId) : undefined;
  return (
    <>
      <PageHeader title={t("nav.inbox")} description={t("a.inbox.desc")} />
      <div role="tablist" aria-label={t("nav.inbox")} className="a-tabs">
        {TABS.map((k) => (
          <button key={k} type="button" role="tab" id={`a-tab-${k}`} aria-selected={tab === k} aria-controls="a-inbox-panel" tabIndex={tab === k ? 0 : -1} className="a-tab" onClick={() => { setTab(k); setPage(1); }}
            onKeyDown={(e) => { const i = TABS.indexOf(k); if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); const n = TABS[(i + (e.key === "ArrowRight" ? 1 : TABS.length - 1)) % TABS.length]; setTab(n); setPage(1); document.getElementById(`a-tab-${n}`)?.focus(); } }}>
            {k === "all" ? t("a.inbox.all") : t(`review.${k}`)} <span className="v3-num v3-muted">{counts[k]}</span>
          </button>))}
      </div>
      <div id="a-inbox-panel" role="tabpanel" aria-labelledby={`a-tab-${tab}`}>
        {inbox.loading && !inbox.data ? <Loading rows={5} /> : inbox.error && !inbox.data ? <ErrorState message={inbox.error} onRetry={inbox.reload} /> : list.length === 0 ? <EmptyState title={t(`a.inb.empty.${emptyKey}`)} detail={emptyKey === "pending" ? t("a.inb.empty.pendingHint") : t("a.inbox.emptyHint")} /> : (
          <>
            <style>{IB_CSS}</style>
            <div className="ib-sort"><label className="t-caption v3-muted" htmlFor="ib-sort">{t("a.inb.sortLabel")}</label>
              <select id="ib-sort" className="v3-select" value={sort} onChange={(e) => { setSort(e.target.value as Sort); setPage(1); }}><option value="recent">{t("a.inb.sort.recent")}</option><option value="severity">{t("a.inb.sort.severity")}</option></select></div>
            <div className="ib-wrap">
              <table className="ib-table" aria-label={t("nav.inbox")}>
                <thead><tr className="t-label">
                  <th scope="col">{t("a.inb.col.decision")}</th><th scope="col">{t("a.inb.col.destination")}</th><th scope="col">{t("a.inb.col.reason")}</th><th scope="col">{t("a.inb.col.dispatch")}</th>
                  <th scope="col">{t("a.inb.col.events")}</th><th scope="col">{t("a.inb.col.seen")}</th><th scope="col">{t("a.inb.col.review")}</th></tr></thead>
                <tbody>
                  {pg.rows.map((c) => (
                    <tr key={c.id} data-selected={c.id === caseId || undefined} onClick={() => navigate({ page: "inbox", caseId: c.id })}>
                      <td><StatusBadge info={c.worst} /></td>
                      <td><button type="button" className="ib-open" onClick={(e) => { e.stopPropagation(); navigate({ page: "inbox", caseId: c.id }); }}>{c.scope}</button><span className="t-caption v3-muted">{t(epistemicState(c.epistemic).labelKey)}</span></td>
                      <td className="t-body-small v3-secondary">{c.findings[0] ? reasonText(locale, sortFindings(c.findings)[0]) : "—"}{c.findings.length > 1 ? ` (+${c.findings.length - 1})` : ""}</td>
                      <td className="t-body-small v3-secondary">{(() => { const oc = outcomeCounts(c); if (!oc.length) return "—"; const mx = mixedLabel(t, oc); return <>{mx && <strong>{mx}</strong>}{mx && <br />}{oc.map(([o, n]) => n > 1 ? `${outcomeText(locale, o)} ×${n}` : outcomeText(locale, o)).join(" · ")}</>; })()}</td>
                      <td className="t-body-small v3-num">{formatNum(locale, c.eventCount)}</td>
                      <td className="t-caption v3-muted v3-num">{rel(c.lastSeen)}</td>
                      <td><StatusBadge info={reviewState(c.review)} /></td>
                    </tr>))}
                </tbody>
              </table>
            </div>
            <Pager page={pg.page} pages={pg.pages} onPage={setPage} />
          </>)}
      </div>
      {selected && <CaseDrawer c={selected} onClose={() => navigate({ page: "inbox" })} review={inbox.review} dismiss={inbox.dismiss} toast={toast} />}
      {caseId && !selected && !inbox.loading && <span className="v3-visually-hidden" role="status">{t("a.inbox.caseMissing")}</span>}
    </>
  );
}

function CaseDrawer({ c, onClose, review, dismiss, toast }: { c: NormCase; onClose: () => void; review: (id: string, s: "pending-review" | "resolved" | "rejected") => Promise<void>; dismiss: (c: NormCase, reason: string) => Promise<void>; toast: { push: (t: string, k?: "ok" | "error") => void }}) {
  const t = useT(); const { locale } = useV3(); const { abs } = useTime();
  const [busy, setBusy] = useState(false); const [dismissing, setDismissing] = useState(false); const [reason, setReason] = useState(t("a.inbox.defaultReason"));
  const run = async (fn: () => Promise<void>) => { setBusy(true); try { await fn(); toast.push(t("a.inbox.recorded")); setDismissing(false); } catch (e) { toast.push(`${t("a.inbox.failed")} ${parseApiError(e).detail}`, "error"); } finally { setBusy(false); } };
  const rs = reviewState(c.review);
  const footer = dismissing ? (
    <div className="a-dismiss">
      <Field label={t("a.inbox.reasonLabel")} value={reason} onChange={setReason} />
      <div className="a-actions"><button type="button" className="v3-btn" data-variant="primary" disabled={busy || !reason.trim()} onClick={() => run(() => dismiss(c, reason.trim()))}>{t("a.inbox.confirmDismiss")}</button><button type="button" className="v3-btn" onClick={() => setDismissing(false)}>{t("common.cancel")}</button></div>
    </div>
  ) : c.review === "pending-review" ? (
    <><button type="button" className="v3-btn" data-variant="primary" disabled={busy} onClick={() => run(() => review(c.id, "resolved"))}>{t("a.inbox.resolve")}</button>
      <button type="button" className="v3-btn" disabled={busy} onClick={() => setDismissing(true)}>{t("a.inbox.dismiss")}</button></>
  ) : (<button type="button" className="v3-btn" disabled={busy} onClick={() => run(() => review(c.id, "pending-review"))}>{t("a.inbox.reopen")}</button>);
  return (
    <Drawer open onClose={onClose} width={520} title={c.scope} footer={footer}>
      <p className="a-inlinegap"><StatusBadge info={rs} /><StatusBadge info={epistemicState(c.epistemic)} /></p>
      <Section id="a-case-glance" title={t("a.inb.glance")}>
        <Dl items={[
          [t("a.inb.g.observed"), t("a.inb.g.observedV", { n: formatNum(locale, c.eventCount), first: Number.isNaN(c.firstSeen) ? "—" : clockTime(c.firstSeen), last: Number.isNaN(c.lastSeen) ? "—" : clockTime(c.lastSeen) })],
          [t("a.inb.g.assessment"), <span key="as"><StatusBadge info={epistemicState(c.epistemic)} /> <span className="v3-secondary">{t(`a.inb.assess.${c.epistemic}`) === `a.inb.assess.${c.epistemic}` ? "" : t(`a.inb.assess.${c.epistemic}`)}</span></span>],
          [t("a.inb.g.decision"), <span key="dc"><StatusBadge info={c.worst} /> <span className="v3-secondary">{t("a.inb.g.decisionV")}</span></span>],
          [t("a.inb.g.dispatch"), <span key="dp">{(() => { const oc = outcomeCounts(c); if (!oc.length) return "—"; const mx = mixedLabel(t, oc); return <>{mx && <strong>{mx}. </strong>}{oc.map(([o, n]) => n > 0 ? `${outcomeText(locale, o)} ×${n}` : outcomeText(locale, o)).join(", ")}{c.outcomes.includes("BLOCKED_BEFORE_UPSTREAM") ? <> <span className="v3-secondary">· {t("a.inb.notReached")}</span></> : null}</>; })()}</span>],
          [t("a.inb.g.review"), <StatusBadge key="rv" info={rs} />],
        ]} />
      </Section>
      <Section id="a-case-what" title={t("a.inbox.what")}>
        <ul className="a-rows a-timeline">
          {c.timeline.map((x, i) => (
            <li key={i} className="a-row a-row--timeline">
              <span className="t-caption v3-muted v3-num" title={abs(x.timestamp)}>{clockTime(x.timestamp)}</span><span className="v3-mono">{x.method}</span>
              <StatusBadge info={decisionState(x.response_decision || x.request_decision)} />
              <span className="t-body-small v3-secondary">{outcomeText(locale, x.outcome)}</span>
              <span className="t-caption v3-muted">{(x.reasons || []).map((r: string) => reasonText(locale, r)).join("; ")}</span>
            </li>))}
        </ul>
      </Section>
      <Section id="a-case-why" title={t("a.inbox.why")}>
        <ul className="a-reasons">{sortFindings(c.findings).map((f) => <li key={f}><span className="t-body">{reasonText(locale, f)}</span> <span className="v3-mono v3-muted">{f}</span></li>)}</ul>
        {c.trustContext && <Dl items={[[t("a.inbox.trust"), <StatusBadge key="t" info={trustState(c.trustContext)} />]]} />}
      </Section>
      <Section id="a-case-evidence" title={t("a.inbox.evidence")}>
        {c.evidenceIds.length === 0 ? <p className="t-body-small v3-secondary">{t("a.inv.noEvidence")}</p> : <ul className="a-reasons">{c.evidenceIds.map((id) => <li key={id} className="v3-mono">{id}</li>)}</ul>}
      </Section>
      <Section id="a-case-policy" title={t("a.inbox.policy")}><p className="t-body-small v3-mono">{c.policyVersion || "—"}</p></Section>
      <Section id="a-case-next" title={t("a.inbox.next")}><p className="t-body">{c.nextStep || t("common.none")}</p></Section>
    </Drawer>
  );
}
