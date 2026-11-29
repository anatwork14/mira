import React, { useState } from "react";
import "./strings";
import type { EventPageProps } from "../types";
import { t3, outcomeText, reasonText } from "../i18n";
import { useActivity, useEvent, useInbox } from "../data";
import { api } from "../../api";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, ErrorState, Loading, useToast } from "../components/Feedback";
import { Icon } from "../components/NavIcon";
import { coverageState, decisionState } from "../state";
import { absoluteTime, formatNum, relativeTime } from "../time";
import { PageHeader } from "./PageHeader";
import { EventSentence } from "./OverviewC";
import { setActivityQuery, tpl } from "./util";

function Step({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return <li className="c-step"><div className="c-step__head"><span className="c-step__num" aria-hidden="true">{n}</span><h2 className="t-section-title">{title}</h2></div>{children}</li>;
}

export default function InvestigationC({ navigate, locale, eventId }: EventPageProps) {
  const T = (k: string, v?: Record<string, string | number>) => t3(locale, k, v);
  const ev = useEvent(eventId); const recent = useActivity(20); const inbox = useInbox(); const toast = useToast();
  const [traceOpen, setTraceOpen] = useState(false); const [reported, setReported] = useState(false); const [sending, setSending] = useState(false);
  const back = <button type="button" className="v3-btn" onClick={() => navigate({ page: "activity" })}><Icon name="ChevronLeft" />{T("c.inv.back")}</button>;

  if (!eventId) {
    return (<><PageHeader title={T("c.inv.title")} lead={T("c.inv.lead")} />
      <div className="c-narrow"><h2 className="t-section-title">{T("c.inv.pick")}</h2>
        {recent.loading && !recent.data && <Loading rows={4} />}{recent.error && <ErrorState message={recent.error} onRetry={recent.reload} />}
        <ul className="c-actrows">{(recent.data ?? []).slice(0, 10).map((e) => (
          <li key={e.id} className="c-actrow"><StatusBadge info={e.state} iconOnly /><p className="t-body"><EventSentence ev={e} locale={locale} /></p>
            <button type="button" className="c-linkbtn t-label" onClick={() => navigate({ page: "investigation", eventId: e.id })}>{T("c.act.open")}</button></li>))}</ul></div></>);
  }
  if (ev.loading && !ev.data) return <><PageHeader title={T("c.inv.title")} lead={T("c.inv.lead")} action={back} /><Loading rows={5} /></>;
  if (ev.error) return <><PageHeader title={T("c.inv.title")} lead={T("c.inv.lead")} action={back} /><ErrorState message={ev.error} onRetry={ev.reload} /></>;
  if (!ev.data) return <><PageHeader title={T("c.inv.title")} lead={T("c.inv.lead")} action={back} /><EmptyState title={T("c.inv.notFound")} /></>;

  const { event: e, norm, trace } = ev.data;
  const reqState = decisionState(e.request_decision); const resState = e.response_decision ? decisionState(e.response_decision) : null;
  const cov = coverageState(e.inspection_coverage); const spans: any[] = trace?.spans || [];
  const related = (inbox.data ?? []).find((c) => (c.raw.flow_ids || []).includes(e.flow_id) || c.scope === norm.host) ?? null;

  const report = async () => {
    setSending(true);
    try {
      if (related) await inbox.dismiss(related, T("c.inv.reportReason"));
      else await api.submitFeedback({ feedback_type: "FALSE_POSITIVE", target_scope: norm.host, reason: T("c.inv.reportReason"), entity_id: e.event_id });
      setReported(true); toast.push(T("c.inv.reported"), "ok");
    } catch { toast.push(T("c.inv.reportFailed"), "error"); } finally { setSending(false); }
  };
  const dirWord = norm.direction;

  return (
    <>
      <PageHeader title={T("c.inv.title")} lead={T("c.inv.lead")} action={back} />
      <ol className="c-steps">
        <Step n={1} title={T("c.inv.q1")}>
          <p className="t-body">{tpl(T(dirWord === "RESPONSE" ? "c.inv.s1.res" : "c.inv.s1.req"), { method: <strong>{norm.method}</strong>, host: <strong className="v3-mono">{norm.host}</strong> })}</p>
          <dl className="c-facts">
            <div><dt>{T("c.inv.fact.time")}</dt><dd>{absoluteTime(locale, e.timestamp)} <span className="v3-muted">({relativeTime(locale, e.timestamp)})</span></dd></div>
            <div><dt>{T("c.inv.fact.direction")}</dt><dd>{T(dirWord === "RESPONSE" ? "dir.response" : "dir.request")}</dd></div>
            <div><dt>{T("c.inv.fact.status")}</dt><dd>{e.status_code ?? "—"}</dd></div>
            <div><dt>{T("c.inv.fact.type")}</dt><dd className="v3-mono">{e.content_type || "—"}</dd></div></dl>
        </Step>
        <Step n={2} title={T("c.inv.q2")}>
          <div className="c-badge-lg"><StatusBadge info={norm.state} /></div>
          <p className="t-body-small v3-secondary">{T("c.inv.decision.request", { d: T(reqState.labelKey) })} · {T("c.inv.decision.response", { d: resState ? T(resState.labelKey) : T("c.inv.decision.none") })}</p>
        </Step>
        <Step n={3} title={T("c.inv.q3")}>
          {norm.reasons.length === 0 ? <p className="t-body-small v3-muted">{T("c.inv.noReasons")}</p> : (
            <ul className="c-reasons">{norm.reasons.map((r) => <li key={r}><span className="t-body">{reasonText(locale, r)}</span><br /><span className="t-caption v3-muted">{T("c.inv.codeNote")}: </span><span className="v3-mono">{r}</span></li>)}</ul>)}
          {(e.matched_rule_ids || []).length > 0 && <p className="t-body-small"><span className="v3-muted">{T("c.inv.rules")}: </span><span className="v3-mono">{(e.matched_rule_ids as string[]).join(", ")}</span></p>}
          {(e.categories || []).length > 0 && <p className="t-body-small"><span className="v3-muted">{T("c.inv.categories")}: </span><span className="v3-mono">{(e.categories as string[]).join(", ")}</span></p>}
        </Step>
        <Step n={4} title={T("c.inv.q4")}>
          {(e.evidence_ids || []).length === 0 ? <p className="t-body-small v3-secondary">{T("c.story.noEvidence")}</p> : (
            <ul className="c-reasons">{(e.evidence_ids as string[]).map((id) => <li key={id}><span className="v3-mono">{id}</span> · <button type="button" className="c-linkbtn" onClick={() => navigate({ page: "knowledge" })}>{T("c.inv.evidenceLink")}</button></li>)}</ul>)}
          <p className="t-body-small v3-secondary">{e.model_invoked ? T("c.inv.model.yes", { v: e.model_version || "?" }) : T("c.inv.model.no")}</p>
        </Step>
        <Step n={5} title={T("c.inv.q5")}>
          <p className="t-body">{outcomeText(locale, e.execution_outcome)}</p>
          <p className="t-body-small">{cov ? <StatusBadge info={cov} /> : <span className="v3-secondary">{T(`coverage.${e.inspection_coverage || "INSPECTED"}`)}</span>}</p>
          <p className="t-caption v3-muted">{T("c.inv.latency", { ms: formatNum(locale, Number(e.latency_ms || 0), 2) })}{e.cache_hit ? ` · ${T("c.inv.cache")}` : ""}</p>
        </Step>
        <Step n={6} title={T("c.inv.q6")}>
          <p className="t-body">{e.safe_resolution || T("c.inv.next.none")}</p>
          <div className="c-actions">
            <button type="button" className="v3-btn" onClick={report} disabled={sending || reported}>{T("c.inv.report")}</button>
            <button type="button" className="v3-btn" onClick={() => { setActivityQuery(norm.host); navigate({ page: "activity" }); }}>{T("c.inv.related")}</button></div>
          {reported && <p className="t-body-small" role="status">{T("c.inv.reported")}</p>}
        </Step>
      </ol>
      <div className="c-narrow">
        <button type="button" className="c-disclose" aria-expanded={traceOpen} onClick={() => setTraceOpen((v) => !v)}><Icon name={traceOpen ? "ChevronUp" : "ChevronDown"} />{T("c.inv.trace")}</button>
        {traceOpen && (spans.length === 0 ? <p className="t-body-small v3-muted c-note">{T("c.inv.trace.none")}</p> : (
          <table className="c-table"><thead><tr><th>{T("c.inv.trace.stage")}</th><th>{T("c.inv.trace.status")}</th><th>{T("c.inv.trace.ms")}</th></tr></thead>
            <tbody>{spans.map((s, i) => <tr key={i}><td className="v3-mono">{s.stage}</td><td>{s.status}</td><td className="v3-num">{formatNum(locale, Number(s.duration_ms ?? 0), 3)}</td></tr>)}</tbody></table>))}
      </div>
    </>
  );
}
