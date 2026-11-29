import React, { useEffect, useState } from "react";
import type { PageProps } from "../types";
import { useT } from "../context";
import { useActivity, useOverview, type Coverage } from "../data";
import { StatusBadge } from "../components/StatusBadge";
import { ErrorState, Loading } from "../components/Feedback";
import { connectionState, modelState, type StateInfo } from "../state";
import { outcomeText, reasonText } from "../i18n";
import { clockTime, formatNum, relativeTime } from "../time";
import { Kbd, useBKeys, useListNav } from "./common";
import EventInspector from "./EventInspector";
import "./strings";

const U = (state: StateInfo["state"], labelKey: string, icon: StateInfo["icon"]): StateInfo => ({ state, labelKey, icon });

export default function OverviewB({ navigate, preset, locale }: PageProps) {
  const t = useT(); const personal = preset === "personal";
  const ov = useOverview("24h");
  const [live, setLive] = useState(true); const [selected, setSelected] = useState<string | undefined>(); const [open, setOpen] = useState(false);
  const stream = useActivity(20, "", "", live && !open ? 4000 : 0);
  const events = stream.data || [];
  useListNav(events.map((e) => e.id), selected, setSelected, (id) => { setSelected(id); setOpen(true); }, true);
  useBKeys((k) => { if (k === "Escape" && open) setOpen(false); });
  useEffect(() => { if (!selected && events.length) setSelected(events[0].id); }, [events, selected]);

  const d = ov.data;
  const needsReview = (d?.cases || []).filter((c) => c.review === "pending-review").length;
  const waiting = (d?.approvals || []).filter((a) => a.status === "PENDING").length;
  return (
    <div className="b-page b-overview" data-inspector={open ? "open" : "closed"}>
      <div className="b-overview__main">
        <h1 className="t-page-title">{t("b.ov.title")}</h1>
        {ov.error && <ErrorState message={ov.error} onRetry={ov.reload} />}
        {ov.loading && !d && <Loading rows={6} />}
        {d && (
          <>
            <section className="b-attention" aria-label={t("b.ov.attention")}>
              <button type="button" className="b-attbtn" data-active={needsReview > 0} onClick={() => navigate({ page: "inbox" })}><span className="t-metric v3-num">{needsReview}</span><span className="t-body-small">{t("b.ov.toReview")}</span></button>
              <button type="button" className="b-attbtn" data-active={waiting > 0} onClick={() => navigate({ page: "ai" })}><span className="t-metric v3-num">{waiting}</span><span className="t-body-small">{t("b.ov.approvalsWaiting")}</span></button>
              {(d.failed.inbox || d.failed.approvals) && <span className="t-caption v3-muted">{t("common.notReported")}: {[d.failed.inbox && t("nav.inbox"), d.failed.approvals && t("nav.ai")].filter(Boolean).join(", ")}</span>}
            </section>

            <section aria-labelledby="b-cov-h">
              <h2 id="b-cov-h" className="t-section-title">{t("b.ov.coverage")}</h2>
              <div className="b-tablewrap">
                <table className="b-table b-coverage">
                  <thead><tr><th scope="col">{t("b.ov.surface")}</th><th scope="col">{t("b.ov.scope")}</th><th scope="col">{t("b.ov.state")}</th><th scope="col">{t("b.ov.last")}</th>{!personal && <th scope="col">{t("b.ov.source")}</th>}</tr></thead>
                  <tbody>{coverageRows(d, t, locale).map((r) => (
                    <tr key={r.id}><th scope="row" className="t-body-small b-strong">{r.surface}</th><td className="t-body-small v3-secondary">{r.scope}</td>
                      <td>{r.states.map((s, i) => <span key={i} className="b-badgegap"><StatusBadge info={s.info} label={s.label} /></span>)}{r.note && <div className="t-caption v3-muted">{r.note}</div>}</td>
                      <td className="t-caption v3-muted">{r.last}</td>{!personal && <td className="v3-mono v3-muted">{r.source}</td>}</tr>))}</tbody>
                </table>
              </div>
            </section>

            <section aria-labelledby="b-cnt-h">
              <h2 id="b-cnt-h" className="t-section-title">{t("b.ov.counters")} <span className="t-caption v3-muted">· {t("b.ov.counterSrc")}</span></h2>
              <dl className="b-counters">
                {counters(d.metrics, locale, t).map((c) => <div key={c.k} className="b-counter"><dt className="t-caption v3-muted">{c.k}</dt><dd className="t-metric v3-num">{c.v}</dd></div>)}
              </dl>
            </section>
          </>
        )}
      </div>

      <section className="b-stream" aria-labelledby="b-live-h">
        <header className="b-stream__head">
          <h2 id="b-live-h" className="t-section-title">{t("b.ov.live")}</h2>
          <label className="b-toggle t-caption"><input type="checkbox" checked={live} onChange={(e) => setLive(e.target.checked)} /> {t("b.ov.liveToggle")}</label>
        </header>
        {stream.error && <ErrorState message={stream.error} onRetry={stream.reload} />}
        {stream.loading && !events.length && <Loading rows={6} />}
        <ul className="b-stream__list" aria-label={t("b.ov.live")}>
          {events.map((e) => (
            <li key={e.id}>
              <button type="button" className="b-streamrow" aria-current={selected === e.id ? "true" : undefined} onClick={() => { setSelected(e.id); setOpen(true); }}>
                <span className="v3-mono v3-muted b-streamrow__t">{clockTime(e.time)}</span>
                <StatusBadge info={e.state} iconOnly />
                <span className="v3-mono b-ellipsis b-streamrow__h">{e.host}</span>
                <span className="t-caption v3-secondary b-ellipsis b-streamrow__r">{e.reasons[0] ? reasonText(locale, e.reasons[0]) : outcomeText(locale, e.outcome)}</span>
                <span className="v3-mono v3-muted b-streamrow__l">{e.latencyMs.toFixed(1)} ms</span>
              </button>
            </li>
          ))}
        </ul>
        {!stream.loading && !events.length && !stream.error && <p className="t-body-small v3-muted b-pad">{t("b.ov.noEvents")}</p>}
        <p className="t-caption v3-muted b-pad"><Kbd>j</Kbd> <Kbd>k</Kbd> · <Kbd>Enter</Kbd> · <Kbd>Esc</Kbd></p>
      </section>
      {open && selected && <EventInspector eventId={selected} onClose={() => setOpen(false)} />}
    </div>
  );
}

interface Row { id: string; surface: string; scope: string; states: { info: StateInfo; label?: string }[]; last: string; source: string; note?: string; }
function coverageRows(d: NonNullable<ReturnType<typeof useOverview>["data"]>, t: ReturnType<typeof useT>, locale: "en" | "vi"): Row[] {
  const c: Coverage = d.coverage; const kh = d.knowledge; const sup = d.supervisor; const nr = t("common.notReported");
  const proxyInfo = !d.healthOk ? connectionState("unreachable") : c.proxy.active ? U("allow", "b.ov.enforcing", "CircleCheck") : U("unknown", "b.ov.noRecent", "CircleHelp");
  const rows: Row[] = [
    { id: "proxy", surface: t("b.ov.proxy"), scope: t("b.ov.proxyScope"), states: [{ info: proxyInfo }], last: c.proxy.lastEvent ? relativeTime(locale, c.proxy.lastEvent) : "—", source: "/api/health · /api/activity", note: c.proxy.active ? t("b.ov.eventsWin", { n: c.proxy.eventsInWindow }) : undefined },
    { id: "browser", surface: t("b.ov.browser"), scope: t("b.ov.browserScope"), states: [{ info: U("unknown", "common.notReported", "CircleHelp") }], last: "—", source: "—" },
    { id: "mcp", surface: t("b.ov.mcp"), scope: t("b.ov.mcpScope"), states: [{ info: U("unknown", "common.notReported", "CircleHelp") }], last: "—", source: "/api/governance/tool-passports", note: c.mcp.passports ? `${t("b.ov.passportsSample", { n: c.mcp.passports })}` : undefined },
    { id: "knowledge", surface: t("b.ov.knowledge"), scope: kh ? t("b.ov.knowledgeScope", { rev: kh.knowledge_revision, n: kh.active_evidence_count }) : nr,
      states: [{ info: !kh ? U("unknown", "common.notReported", "CircleHelp") : kh.e5_status === "ready" ? U("info", "b.ov.e5Ready", "Info") : U("degraded", "b.ov.e5NotReady", "TriangleAlert") }], last: "—", source: "/api/knowledge/health" },
    { id: "models", surface: t("b.ov.models"), scope: sup ? t("b.ov.modelsScope", { p: sup.profile }) : nr,
      states: sup ? (["qwen", "e5"] as const).filter((m) => sup.models?.[m]).map((m) => ({ info: modelState(sup.models[m].state, sup.profile), label: `${m === "qwen" ? "Qwen" : "E5"}: ${t(modelState(sup.models[m].state, sup.profile).labelKey)}` })) : [{ info: U("unknown", "common.notReported", "CircleHelp") }], last: "—", source: "/api/runtime/supervisor" },
    { id: "notcovered", surface: t("b.ov.notCovered"), scope: t("b.ov.notCoveredList"), states: [{ info: U("unsupported", "state.unsupported", "Ban") }], last: "—", source: "docs/LIMITATIONS.md",
      note: d.coverage.unsupportedCount > 0 ? t("b.ov.unsupportedN", { n: d.coverage.unsupportedCount }) : undefined },
  ];
  return rows;
}
function counters(m: any, locale: "en" | "vi", t: ReturnType<typeof useT>) {
  const n = (v: any, digits = 0) => (m ? formatNum(locale, v, digits) : t("common.notReported"));
  return [
    { k: t("b.ov.c.observed"), v: n(m?.observed_flows) }, { k: t("b.ov.c.forwarded"), v: n(m?.forwarded_requests) }, { k: t("b.ov.c.blocked"), v: n(m?.blocked_requests) }, { k: t("b.ov.c.withheld"), v: n(m?.withheld_responses) },
    { k: t("b.ov.c.held"), v: n(m?.warn_count) }, { k: t("b.ov.c.unsupported"), v: n(m?.unsupported_count) }, { k: t("b.ov.c.latency"), v: m ? `${formatNum(locale, m.p50_latency_ms, 2)} / ${formatNum(locale, m.p95_latency_ms, 2)} ms` : t("common.notReported") }, { k: t("b.ov.c.models"), v: n(m?.model_invocations) },
  ];
}
