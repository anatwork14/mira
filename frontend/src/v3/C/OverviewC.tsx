import React, { useState } from "react";
import "./strings";
import type { PageProps } from "../types";
import { t3 } from "../i18n";
import { useOverview, RANGE_MS, type NormEvent, type RangeKey } from "../data";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { Icon } from "../components/NavIcon";
import { formatNum, relativeTime } from "../time";
import { outcomeText, reasonText } from "../i18n";
import { coverageState } from "../state";
import { PageHeader, Panel, Section } from "./PageHeader";
import { firstReason, tpl } from "./util";

const RANGES: RangeKey[] = ["1h", "24h", "7d"];

export function EventSentence({ ev, locale }: { ev: NormEvent; locale: PageProps["locale"] }) {
  const T = (k: string) => t3(locale, k);
  const reason = firstReason(locale, ev.reasons) ?? T("c.act.noReason");
  const verb = T(`c.act.verb.${ev.state.state === "allow" ? "allow" : ev.state.state === "hold" ? "hold" : ev.state.state === "deny" ? "deny" : "unknown"}`);
  const template = T(ev.direction === "RESPONSE" ? "c.act.res" : "c.act.req");
  return <>{tpl(template, { time: <span className="v3-muted">{relativeTime(locale, ev.time)}</span>, host: <strong className="v3-mono">{ev.host}</strong>, verb: <strong>{verb}</strong>, reason })}</>;
}

export default function OverviewC({ navigate, preset, locale }: PageProps) {
  const T = (k: string, v?: Record<string, string | number>) => t3(locale, k, v);
  const [range, setRange] = useState<RangeKey>("24h");
  const o = useOverview(range);
  const d = o.data;
  const needsCases = d ? d.cases.filter((c) => c.review === "pending-review").length : 0;
  const needsApprovals = d ? d.approvals.filter((a) => a.status === "PENDING").length : 0;
  const [techOpen, setTechOpen] = useState(false);
  const inRange = d ? d.events.filter((e) => Number.isNaN(e.time) || Date.now() - e.time <= RANGE_MS[range]) : [];
  const showTech = preset !== "personal";

  return (
    <>
      <PageHeader title={T("c.overview.title")} lead={T("c.overview.lead")}
        action={<button type="button" className="v3-btn" data-variant="primary" onClick={() => navigate({ page: "inbox" })}>{T("c.overview.action")}</button>} />
      {o.loading && !d && <Loading rows={5} />}
      {o.error && !d && <ErrorState message={o.error} onRetry={o.reload} />}
      {d && (<>
        <div className="c-band">
          <Panel id="c-protected" title={T("c.q.protected")}>
            <p className="t-body-small v3-secondary">{T("c.cov.summary", { n: d.coverage.enforcingSurfaces })} {T("c.cov.summary.note")}</p>
            <div className="c-stack">
              <div className="c-covrow">
                <div className="c-covrow__head"><h3 className="t-subsection">{T("c.cov.proxy.name")}</h3>
                  <StatusBadge info={!d.healthOk ? { state: "degraded", labelKey: "state.degraded", icon: "TriangleAlert" } : d.coverage.proxy.active ? { state: "info", labelKey: "state.info", icon: "Info" } : { state: "unknown", labelKey: "state.unknown", icon: "CircleHelp" }}
                    label={!d.healthOk ? T("c.cov.proxy.down") : d.coverage.proxy.active ? T("c.cov.proxy.on", { n: formatNum(locale, d.coverage.proxy.eventsInWindow) }) : T("c.cov.proxy.idle")} /></div>
                <p className="t-body-small v3-secondary">{T("c.cov.proxy.desc")}</p></div>
              <div className="c-covrow">
                <div className="c-covrow__head"><h3 className="t-subsection">{T("c.cov.browser.name")}</h3><StatusBadge info={{ state: "unknown", labelKey: "common.notReported", icon: "CircleHelp" }} /></div>
                <p className="t-body-small v3-secondary">{T("c.cov.browser.desc")}</p></div>
              <div className="c-covrow">
                <div className="c-covrow__head"><h3 className="t-subsection">{T("c.cov.mcp.name")}</h3><StatusBadge info={{ state: "unknown", labelKey: "common.notReported", icon: "CircleHelp" }} /></div>
                <p className="t-body-small v3-secondary">{T("c.cov.mcp.desc")}</p>
                <p className="t-caption v3-muted">{T("c.cov.mcp.note")}{d.coverage.mcp.passports > 0 && <> · {T("c.cov.mcp.sample", { n: d.coverage.mcp.passports })}</>}</p></div>
            </div>
          </Panel>

          <Panel id="c-notcovered" title={T("c.q.notCovered")}>
            <p className="t-body-small v3-secondary">{T("c.nc.lead")}</p>
            <ul className="c-list t-body-small">{["quic", "pinned", "ws", "nonhttp", "remoteMcp"].map((k) => <li key={k}>{T(`c.nc.${k}`)}</li>)}</ul>
            {d.coverage.unsupportedCount > 0 && <p className="t-body-small"><StatusBadge info={{ state: "unsupported", labelKey: "state.unsupported", icon: "Ban" }} /> {T("c.nc.unsupported", { n: formatNum(locale, d.coverage.unsupportedCount) })}</p>}
            <p className="t-caption v3-muted">{T("c.nc.notReported")}</p>
            <WhyDisclosure locale={locale} />
          </Panel>

          <Panel id="c-needs" title={T("c.q.needsYou")}>
            {d.failed.inbox && d.failed.approvals ? <p className="t-body-small v3-muted">{T("c.needs.unavailable")}</p> : needsCases + needsApprovals === 0 ? <p className="t-body v3-secondary">{T("c.needs.none")}</p> : null}
            <div className="c-stack">
              <div className="c-metric"><div className="c-metric__row"><span className="t-label v3-muted">{T("c.needs.cases")}</span><span className="t-metric">{d.failed.inbox ? "—" : formatNum(locale, needsCases)}</span></div>
                {needsCases > 0 && <button type="button" className="v3-btn" onClick={() => navigate({ page: "inbox" })}>{T("c.needs.reviewCases", { n: needsCases })}</button>}</div>
              <div className="c-metric"><div className="c-metric__row"><span className="t-label v3-muted">{T("c.needs.approvals")}</span><span className="t-metric">{d.failed.approvals ? "—" : formatNum(locale, needsApprovals)}</span></div>
                {needsApprovals > 0 && <button type="button" className="v3-btn" onClick={() => navigate({ page: "ai" })}>{T("c.needs.decide", { n: needsApprovals })}</button>}</div>
            </div>
          </Panel>
        </div>

        <Section id="c-activity" title={T("c.act.title")} right={
          <label className="c-field"><span className="v3-visually-hidden">{T("c.act.range")}</span>
            <select className="v3-select" value={range} onChange={(e) => setRange(e.target.value as RangeKey)} aria-label={T("c.act.range")}>{RANGES.map((r) => <option key={r} value={r}>{T(`c.act.range.${r}`)}</option>)}</select></label>}>
          {d.failed.activity ? <ErrorState onRetry={o.reload} /> : inRange.length === 0 ? <EmptyState title={d.events.length === 0 ? T("c.act.empty") : T("c.act.emptyRange")} /> : (
            <ul className="c-actrows">
              {inRange.slice(0, 6).map((ev) => { const cov = coverageState(ev.coverage); return (
                <li key={ev.id} className="c-actrow">
                  <StatusBadge info={ev.state} iconOnly />
                  <div className="c-actrow__text"><p className="t-body"><EventSentence ev={ev} locale={locale} /></p>
                    <p className="t-caption v3-muted">{outcomeText(locale, ev.outcome)}{cov && <> · {t3(locale, cov.labelKey)}</>}{ev.reasons[0] && <> · <span className="v3-mono">{ev.reasons[0]}</span></>}</p></div>
                  <button type="button" className="c-linkbtn t-label" onClick={() => navigate({ page: "investigation", eventId: ev.id })} aria-label={`${T("c.act.open")}: ${ev.host}`}>{T("c.act.open")}</button>
                </li>); })}
            </ul>)}
        </Section>

        <Section id="c-do" title={T("c.do.title")}>
          <div className="c-do">
            {([["inbox", "Inbox", "inbox"], ["web", "Globe", "web"], ["ai", "Bot", "ai"], ["settings", "Settings", "appearance"]] as const).map(([page, icon, key]) => (
              <button key={key} type="button" className="c-do__btn" onClick={() => navigate({ page })}>
                <span className="c-do__title t-subsection"><Icon name={icon} size={18} />{T(`c.do.${key}`)}</span><span className="t-body-small v3-secondary">{T(`c.do.${key}.d`)}</span></button>))}
          </div>
        </Section>

        {showTech && d.metrics && (
          <Section id="c-tech" title={T("c.tech.title")} right={<button type="button" className="c-disclose" aria-expanded={techOpen} onClick={() => setTechOpen((v) => !v)}><Icon name={techOpen ? "ChevronUp" : "ChevronDown"} />{techOpen ? T("common.close") : T("common.showMore")}</button>}>
            {techOpen && (<>
              <dl className="c-dl">
                {([["observed", d.metrics.observed_flows], ["forwarded", d.metrics.forwarded_requests], ["blocked", d.metrics.blocked_requests], ["withheld", d.metrics.withheld_responses], ["warn", d.metrics.warn_count], ["unsupported", d.metrics.unsupported_count]] as const).map(([k, v]) => <div key={k}><dt>{T(`c.tech.${k}`)}</dt><dd>{formatNum(locale, v)}</dd></div>)}
                <div><dt>{T("c.tech.p50")}</dt><dd>{formatNum(locale, d.metrics.p50_latency_ms, 2)}</dd></div>
                <div><dt>{T("c.tech.p95")}</dt><dd>{formatNum(locale, d.metrics.p95_latency_ms, 2)}</dd></div>
                <div><dt>{T("c.tech.models")}</dt><dd>{formatNum(locale, d.metrics.model_invocations)}</dd></div>
                <div><dt>{T("c.tech.cacheHits")}</dt><dd>{formatNum(locale, d.metrics.cache_hits)}</dd></div>
                <div><dt>{T("c.tech.queue")}</dt><dd>{formatNum(locale, d.metrics.queue_depth)}</dd></div>
                {d.knowledge && <div><dt>{T("c.tech.knowledge")}</dt><dd>{formatNum(locale, d.knowledge.knowledge_revision)}</dd></div>}
              </dl>
              <p className="t-caption v3-muted">{T("c.tech.scope")}</p></>)}
          </Section>)}
      </>)}
    </>
  );
}

function WhyDisclosure({ locale }: { locale: PageProps["locale"] }) {
  const [open, setOpen] = useState(false);
  return (<div><button type="button" className="c-disclose" aria-expanded={open} onClick={() => setOpen((v) => !v)}><Icon name={open ? "ChevronUp" : "ChevronDown"} />{t3(locale, "c.nc.why")}</button>
    {open && <p className="t-body-small v3-secondary c-note" style={{ marginTop: 8 }}>{t3(locale, "c.nc.whyText")}</p>}</div>);
}
void reasonText;
