import React from "react";
import type { EventPageProps, PresetId } from "../types";
import { useEvent } from "../data";
import { useT, useV3 } from "../context";
import { StatusBadge } from "../components/StatusBadge";
import { Drawer } from "../components/Drawer";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { coverageState, decisionState, labelFor, outcomeState } from "../state";
import { hasKey, outcomeText, reasonText, t3 } from "../i18n";
import { Dl, PageHeader, Section, Tag, useTime } from "./parts";
import "./strings.C";

/** Event detail used by BOTH the 640 px drawer and the full page (spec A.6): What · Decision · Why · Evidence · Outcome · Next step · Trace. */
export function EventBody({ eventId, preset, navigate }: { eventId: string; preset: PresetId; navigate: (r: any) => void }) {
  const t = useT(); const { locale } = useV3(); const { abs, rel } = useTime(); const q = useEvent(eventId);
  if (q.loading && !q.data) return <Loading rows={5} />;
  if (q.error) return <ErrorState message={q.error} onRetry={q.reload} />;
  if (!q.data) return <EmptyState title={t("a.inv.notFound")} detail={t("a.inv.notFoundHint")} />;
  const ev = q.data.event; const n = q.data.norm; const cov = coverageState(ev.inspection_coverage); const oState = outcomeState(ev.execution_outcome);
  const spans: any[] = q.data.trace?.spans || [];
  const side = (raw: string | null | undefined) => (raw ? <StatusBadge info={decisionState(raw)} /> : <span className="t-body-small v3-muted">{t("a.inv.notReached")}</span>);
  const verdict = labelFor(locale, n.state);
  const summary = n.reasons.length ? t("a.inv.sum", { host: n.host, verdict, reason: reasonText(locale, n.reasons[0]) }) : t("a.inv.sumNoReason", { host: n.host, verdict });
  const rcptKey = `a.inv.rcpt.${ev.execution_outcome}`; const receipt = t(hasKey(locale, rcptKey) ? rcptKey : "a.inv.rcpt.unknown");
  return (
    <div className="a-event">
      <p className="t-body a-strong" data-testid="inv-summary">{summary}</p>
      <Section id="a-ev-what" title={t("a.inv.what")}>
        <h3 className="t-section-title v3-mono a-host">{n.host}</h3>
        <Dl items={[[t("a.inv.method"), ev.http_method || "—"], [t("a.inv.direction"), t(n.direction === "RESPONSE" ? "dir.response" : "dir.request")], [t("a.inv.time"), `${abs(ev.timestamp)} (${rel(ev.timestamp)})`], [t("a.inv.status"), ev.status_code ?? "—"], [t("a.inv.contentType"), ev.content_type || "—"]]} />
      </Section>
      <Section id="a-ev-decision" title={t("a.inv.decision")}>
        <div className="a-bigbadge"><StatusBadge info={n.state} /></div>
        <Dl items={[[t("dir.request"), side(ev.request_decision)], [t("dir.response"), side(ev.response_decision)]]} />
      </Section>
      <Section id="a-ev-why" title={t("a.inv.why")}>
        {n.reasons.length === 0 ? <p className="t-body-small v3-muted">{t("common.none")}</p> : (
          <ul className="a-reasons">{n.reasons.map((c) => <li key={c}><span className="t-body">{reasonText(locale, c)}</span><span className="v3-mono v3-muted"> {c}</span></li>)}</ul>)}
        <Dl items={[[t("a.inv.rules"), (ev.matched_rule_ids || []).length ? <span className="v3-mono">{ev.matched_rule_ids.join(", ")}</span> : t("common.none")], [t("a.inv.categories"), (ev.categories || []).length ? <span className="v3-mono">{ev.categories.join(", ")}</span> : t("common.none")]]} />
      </Section>
      <Section id="a-ev-evidence" title={t("a.inv.evidence")}>
        {(ev.evidence_ids || []).length === 0 ? <p className="t-body-small v3-secondary">{t("a.inv.noEvidence")}</p> : (
          <ul className="a-reasons">{ev.evidence_ids.map((id: string) => <li key={id}><button type="button" className="v3-link v3-mono" onClick={() => navigate({ page: "knowledge" })}>{id}</button></li>)}</ul>)}
      </Section>
      <Section id="a-ev-outcome" title={t("a.inv.receipt")}>
        <p className="t-body-small v3-secondary">{t("a.inv.receiptHint")}</p>
        <p className="t-body" data-testid="inv-receipt">{receipt}</p>
        <Dl items={[
          [t("a.inv.policyHeading"), (ev.evidence_ids || []).length ? t("a.inv.basisEvidence") : t("a.inv.basisPolicy")],
          [t("a.inv.outcomeLabel"), <span key="o" className="a-inlinegap">{outcomeText(locale, ev.execution_outcome)}{oState && <StatusBadge info={oState} />}</span>],
          [t("a.inv.coverage"), cov ? <StatusBadge info={cov} /> : <span>{t("coverage.INSPECTED")}</span>],
          [t("a.inv.latency"), `${Number(ev.latency_ms || 0).toFixed(2)} ms`],
          [t("a.inv.model"), ev.model_invoked ? t("a.inv.modelYes", { v: ev.model_version || "—" }) : t("a.inv.modelNo")],
          [t("a.inv.cache"), ev.cache_hit ? t("a.inv.yes") : t("a.inv.no")]]} />
      </Section>
      <Section id="a-ev-next" title={t("a.inv.next")}>
        <p className="t-body">{ev.safe_resolution || t("common.none")}</p>
      </Section>
      <Section id="a-ev-trace" title={t("a.inv.trace")}>
        <details open={preset === "developer"} className="a-details">
          <summary className="t-body-small">{t("a.inv.traceSummary", { n: spans.length })}</summary>
          {spans.length === 0 ? <p className="t-body-small v3-muted">{t("a.inv.noTrace")}</p> : (
            <ul className="a-rows a-spans">{spans.map((s, i) => <li key={i} className="a-row a-row--span"><span className="v3-mono">{s.stage}</span><Tag state={s.status === "executed" ? "info" : "unknown"} label={String(s.status)} /><span className="t-body-small v3-num">{Number(s.duration_ms || 0).toFixed(3)} ms</span></li>)}</ul>)}
        </details>
      </Section>
    </div>
  );
}

/** 640 px drawer opened from Activity / Overview / Inbox via #tab=activity&event=ID. */
export function InvestigationDrawer({ eventId, onClose, preset, navigate }: { eventId: string; onClose: () => void; preset: PresetId; navigate: (r: any) => void }) {
  const t = useT();
  return (
    <Drawer open onClose={onClose} width={640} title={t("nav.investigation")} footer={<button type="button" className="v3-btn" onClick={() => navigate({ page: "investigation", eventId })}>{t("common.openFullPage")}</button>}>
      <EventBody eventId={eventId} preset={preset} navigate={navigate} />
    </Drawer>
  );
}

/** Full page: single column at 1120 px (route #tab=investigation&event=ID). */
export default function InvestigationA({ eventId, navigate, preset, locale }: EventPageProps) {
  const t = (k: string, v?: Record<string, string | number>) => t3(locale, k, v);
  return (
    <>
      <PageHeader title={t("nav.investigation")} description={t("a.inv.desc")} actions={<button type="button" className="v3-btn" onClick={() => navigate({ page: "activity", eventId })}>{t("common.back")}</button>} />
      {eventId ? <EventBody eventId={eventId} preset={preset} navigate={navigate} /> : <EmptyState title={t("a.inv.pick")} detail={t("a.inv.pickHint")} action={<button type="button" className="v3-link" onClick={() => navigate({ page: "activity" })}>{t("nav.activity")}</button>} />}
    </>
  );
}
