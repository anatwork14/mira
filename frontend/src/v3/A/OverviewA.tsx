import React, { useState } from "react";
import type { PageProps } from "../types";
import { useOverview, RANGE_MS, type RangeKey } from "../data";
import { useT } from "../context";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { Icon } from "../components/NavIcon";
import { approvalState } from "../state";
import { outcomeText, reasonText } from "../i18n";
import { formatNum, clockTime } from "../time";
import { PageHeader, Section, Tag, sortFindings, useTime } from "./parts";

/** Porcelain Overview ("status report"): coverage-first. It never claims more than the API reports (spec A.4, §0.7). */
export default function OverviewA({ navigate, preset, locale }: PageProps) {
  const t = useT(); const { rel } = useTime(); const [range, setRange] = useState<RangeKey>("24h"); const ov = useOverview(range);
  if (ov.loading && !ov.data) return <><PageHeader title={t("nav.overview")} /><Loading rows={6} /></>;
  if (!ov.data) return <><PageHeader title={t("nav.overview")} /><ErrorState message={ov.error || undefined} onRetry={ov.reload} /></>;
  const d = ov.data; const cov = d.coverage; const now = Date.now();
  const pending = d.cases.filter((c) => c.review === "pending-review"); const pendingAppr = d.approvals.filter((a) => a.status === "PENDING");
  const recent = d.events.filter((e) => !Number.isNaN(e.time) && now - e.time <= RANGE_MS[range]).slice(0, 8);
  const m = d.metrics; const showPipeline = preset !== "personal";
  const headline = d.healthOk ? t("a.ov.headline", { n: cov.enforcingSurfaces, total: 3 }) : t("conn.unreachable");
  return (
    <>
      <PageHeader title={headline} description={undefined} />
      <p className="t-body-small v3-secondary a-statusline">
        {cov.proxy.lastEvent ? t("a.ov.lastDecision", { when: rel(cov.proxy.lastEvent) }) : t("a.ov.noDecisions")}{" "}
        {d.knowledge ? t("a.ov.kbRevision", { rev: d.knowledge.knowledge_revision }) : t("a.ov.kbMissing")}
      </p>
      {Object.values(d.failed).some(Boolean) && <ErrorState message={Object.entries(d.failed).filter(([, v]) => v).map(([k]) => k).join(", ")} onRetry={ov.reload} />}

      <Section id="a-cov" title={t("a.ov.covers")}>
        <ul className="a-rows" aria-label={t("a.ov.covers")}>
          <li className="a-row a-row--cov">
            <div><div className="t-subsection">Proxy Guard</div><p className="t-body-small v3-secondary">{t("a.ov.proxyScope")}</p></div>
            <div>{!d.healthOk ? <Tag state="degraded" label={t("conn.unreachable")} /> : cov.proxy.active ? <Tag state="allow" label={t("a.ov.proxyActive", { n: cov.proxy.eventsInWindow })} /> : <Tag state="info" label={t("a.ov.proxyIdle")} />}</div>
          </li>
          <li className="a-row a-row--cov">
            <div><div className="t-subsection">Browser Guard</div><p className="t-body-small v3-secondary">{t("a.ov.browserScope")}</p></div>
            <div><Tag state="unknown" label={t("common.notReported")} /></div>
          </li>
          <li className="a-row a-row--cov">
            <div><div className="t-subsection">MCP Gateway</div><p className="t-body-small v3-secondary">{t("a.ov.mcpScope")}</p></div>
            <div><Tag state="info" label={`${t("a.ov.passports", { n: cov.mcp.passports })} · ${t("common.sampleData")}`} /></div>
          </li>
          <li className="a-row a-row--cov">
            <div><div className="t-subsection">{t("a.ov.notCovered")}</div><p className="t-body-small v3-secondary">{t("a.ov.notCoveredList")}{cov.unsupportedCount > 0 ? ` ${t("a.ov.unsupportedCount", { n: formatNum(locale, cov.unsupportedCount) })}` : ""}</p></div>
            <div><Tag state="unsupported" label={t("state.unsupported")} /></div>
          </li>
        </ul>
      </Section>

      <Section id="a-need" title={t("a.ov.needs")}>
        {pending.length === 0 && pendingAppr.length === 0 ? (
          <p className="a-calm"><StatusBadge info={{ state: "info", labelKey: "", icon: "Info" }} label={t("a.ov.nothingNeeds")} /></p>
        ) : (
          <ul className="a-rows">
            {pending.slice(0, 3).map((c) => (
              <li key={c.id}><button type="button" className="a-row a-row--need a-rowbtn" onClick={() => navigate({ page: "inbox", caseId: c.id })}>
                <StatusBadge info={c.worst} /><span className="t-body a-strong">{c.scope}</span>
                <span className="t-body-small v3-secondary">{c.findings[0] ? reasonText(locale, sortFindings(c.findings)[0]) : "—"}{c.findings.length > 1 ? ` (+${c.findings.length - 1})` : ""}</span>
                <span className="t-caption v3-muted">{rel(c.lastSeen)}</span></button></li>
            ))}
            {pendingAppr.slice(0, 3).map((a) => (
              <li key={a.id}><button type="button" className="a-row a-row--need a-rowbtn" onClick={() => navigate({ page: "ai" })}>
                <StatusBadge info={approvalState(a.status, a.consumed)} /><span className="t-body a-strong">{a.raw.tool_id}</span>
                <span className="t-body-small v3-secondary">{a.raw.principal_id} → {a.raw.destination}</span>
                <span className="t-caption v3-muted">{rel(a.createdAt)}</span></button></li>
            ))}
          </ul>
        )}
        <div className="a-links">
          {pending.length > 0 && <button type="button" className="v3-link" onClick={() => navigate({ page: "inbox" })}>{t("a.ov.viewAllCases", { n: pending.length })}</button>}
          {pendingAppr.length > 0 && <button type="button" className="v3-link" onClick={() => navigate({ page: "ai" })}>{t("a.ov.viewAllApprovals", { n: pendingAppr.length })}</button>}
        </div>
      </Section>

      <Section id="a-recent" title={t("a.ov.recent")} aside={
        <label className="a-inline"><span className="t-caption v3-muted">{t("a.ov.range")}</span>
          <select className="v3-select" value={range} onChange={(e) => setRange(e.target.value as RangeKey)}><option value="1h">{t("a.range.1h")}</option><option value="24h">{t("a.range.24h")}</option><option value="7d">{t("a.range.7d")}</option></select></label>}>
        {recent.length === 0 ? <EmptyState title={t("a.ov.noRecent")} detail={t("a.ov.noRecentHint")} /> : (
          <ul className="a-rows">
            {recent.map((e) => (
              <li key={e.id}><button type="button" className="a-row a-row--event a-rowbtn" onClick={() => navigate({ page: "activity", eventId: e.id })}>
                <span className="t-caption v3-muted v3-num" title={clockTime(e.time)}>{rel(e.time)}</span>
                <span className="t-body a-strong v3-mono">{e.host}</span><StatusBadge info={e.state} />
                <span className="t-body-small v3-secondary">{outcomeText(locale, e.outcome)}</span>
                <span className="t-body-small v3-secondary">{e.reasons[0] ? reasonText(locale, e.reasons[0]) : "—"}</span></button></li>
            ))}
          </ul>
        )}
      </Section>

      <p className="t-body-small v3-secondary a-totals" aria-label={t("a.ov.totals")}>
        {m ? t("a.ov.totalsLine", { observed: formatNum(locale, m.observed_flows), sent: formatNum(locale, m.forwarded_requests), stopped: formatNum(locale, m.blocked_requests), withheld: formatNum(locale, m.withheld_responses), held: formatNum(locale, m.warn_count) }) : t("common.notReported")}
      </p>

      {showPipeline && m && (
        <Section id="a-pipe" title={t("a.ov.pipeline")}>
          <dl className="a-metrics">
            {([["a.ov.p50", `${formatNum(locale, m.p50_latency_ms, 2)} ms`], ["a.ov.p95", `${formatNum(locale, m.p95_latency_ms, 2)} ms`], ["a.ov.models", formatNum(locale, m.model_invocations)], ["a.ov.cache", `${formatNum(locale, m.cache_hits)} / ${formatNum(locale, m.cache_misses)}`], ["a.ov.queue", formatNum(locale, m.queue_depth)]] as const).map(([k, v]) => (
              <div key={k}><dt className="t-label v3-muted">{t(k)}</dt><dd className="t-metric">{v}</dd></div>))}
          </dl>
          {d.supervisor?.models && <p className="t-body-small v3-secondary">{Object.entries(d.supervisor.models).map(([name, mod]: [string, any]) => `${name}: ${t(mod.state === "READY" ? "model.loaded" : "model.not_loaded")}`).join(" · ")}</p>}
        </Section>
      )}

      <Section id="a-do" title={t("a.ov.can")}>
        <ul className="a-links a-links--do">
          {([["inbox", "Inbox", "a.ov.doInbox"], ["web", "Globe", "a.ov.doWeb"], ["ai", "Bot", "a.ov.doAi"], ["settings", "Settings", "a.ov.doSettings"]] as const).map(([page, icon, key]) => (
            <li key={page}><button type="button" className="v3-link a-linkicon" onClick={() => navigate({ page })}><Icon name={icon} />{t(key)}</button></li>))}
        </ul>
      </Section>
    </>
  );
}
