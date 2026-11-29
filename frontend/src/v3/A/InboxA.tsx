import React, { useMemo, useState } from "react";
import type { InboxPageProps } from "../types";
import { useInbox, parseApiError, type NormCase } from "../data";
import { useT, useV3 } from "../context";
import { StatusBadge } from "../components/StatusBadge";
import { Drawer } from "../components/Drawer";
import { EmptyState, ErrorState, Loading, useToast } from "../components/Feedback";
import { epistemicState, reviewState, trustState, decisionState } from "../state";
import { outcomeText, reasonText } from "../i18n";
import { clockTime } from "../time";
import { Dl, Field, PageHeader, Pager, paginate, Section, sortFindings, useTime } from "./parts";

type Tab = "pending-review" | "resolved" | "rejected" | "all";
const TABS: Tab[] = ["pending-review", "resolved", "rejected", "all"];

/** Security Inbox (spec A.5): underline tabs with counts, 64 px hairline rows, 25/page, 520 px drawer, real ReviewStatus actions. */
export default function InboxA({ caseId, navigate }: InboxPageProps) {
  const t = useT(); const { locale } = useV3(); const { rel } = useTime(); const toast = useToast();
  const inbox = useInbox(); const [tab, setTab] = useState<Tab>("pending-review"); const [page, setPage] = useState(1);
  const cases = inbox.data || [];
  const counts = useMemo(() => ({ "pending-review": cases.filter((c) => c.review === "pending-review").length, resolved: cases.filter((c) => c.review === "resolved").length, rejected: cases.filter((c) => c.review === "rejected").length, all: cases.length }), [cases]);
  const list = tab === "all" ? cases : cases.filter((c) => c.review === tab); const pg = paginate(list, page);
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
        {inbox.loading && !inbox.data ? <Loading rows={5} /> : inbox.error && !inbox.data ? <ErrorState message={inbox.error} onRetry={inbox.reload} /> : list.length === 0 ? <EmptyState title={t("a.inbox.empty")} detail={t("a.inbox.emptyHint")} /> : (
          <>
            <ul className="a-rows" aria-label={t("nav.inbox")}>
              {pg.rows.map((c) => (
                <li key={c.id}>
                  <button type="button" className="a-row a-row--case a-rowbtn" onClick={() => navigate({ page: "inbox", caseId: c.id })}>
                    <StatusBadge info={c.worst} />
                    <span><span className="t-body a-strong v3-mono">{c.scope}</span><br /><span className="t-caption v3-muted">{t(epistemicState(c.epistemic).labelKey)}</span></span>
                    <span className="t-body-small v3-secondary">{c.findings[0] ? reasonText(locale, sortFindings(c.findings)[0]) : "—"}{c.findings.length > 1 ? ` (+${c.findings.length - 1})` : ""}</span>
                    <span className="t-body-small v3-secondary">{c.outcomes.length ? `${c.outcomes.slice(0, 2).map((o) => outcomeText(locale, o)).join(", ")}${c.outcomes.length > 2 ? ` (+${c.outcomes.length - 2})` : ""}` : "—"}</span>
                    <span className="t-body-small v3-num">{c.eventCount} {t(c.eventCount === 1 ? "common.event" : "common.events")}</span>
                    <span className="t-caption v3-muted v3-num">{rel(c.lastSeen)}</span>
                  </button>
                </li>))}
            </ul>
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
