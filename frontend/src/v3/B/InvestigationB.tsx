import React, { useEffect, useMemo, useState } from "react";
import { Search } from "lucide-react";
import type { EventPageProps, PageId } from "../types";
import { useT, useV3 } from "../context";
import { useActivity, useEvent, type NormEvent } from "../data";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { coverageState, decisionState, outcomeState } from "../state";
import { outcomeText, reasonText } from "../i18n";
import { absoluteTime, clockTime } from "../time";
import { reasonCodes, matchedRuleIds } from "../../lib/events";
import { Kbd, ListPortal, useBKeys, useListNav } from "./common";
import EventInspector from "./EventInspector";
import "./strings";

const EMPTY_EV: NormEvent[] = [];

/** Three-pane investigation (spec B.6). Used for BOTH the `investigation` and `activity` routes (`page` prop). */
export default function InvestigationB({ navigate, eventId, locale, page = "investigation" }: EventPageProps & { page?: PageId }) {
  const t = useT(); const { preset } = useV3(); void preset;
  const [q, setQ] = useState(""); const [decision, setDecision] = useState(""); const [dir, setDir] = useState(""); const [cat, setCat] = useState("");
  const act = useActivity(80, q, decision, 0); const raw = act.data ?? EMPTY_EV;
  const cats = useMemo(() => [...new Set(raw.flatMap((e) => (e.raw.categories || []) as string[]))].sort(), [raw]);
  const events = useMemo(() => raw.filter((e) => (!dir || e.direction === dir) && (!cat || (e.raw.categories || []).includes(cat))), [raw, dir, cat]);
  const [localSel, setLocalSel] = useState<string | undefined>();
  const [inspectorOpen, setInspectorOpen] = useState(() => (typeof window === "undefined" ? true : window.innerWidth >= 1280));   // narrow viewports: the inspector is an overlay, so it starts closed
  const selected = eventId ?? localSel ?? events[0]?.id;
  const go = (id: string) => { setLocalSel(id); navigate({ page, eventId: id }); };
  useListNav(events.map((e) => e.id), selected, go, () => setInspectorOpen(true));
  useBKeys((k) => { if (k === "Escape") setInspectorOpen(false); });
  const detail = useEvent(selected);
  useEffect(() => { if (selected) setInspectorOpen((v) => v); }, [selected]);

  useEffect(() => { (document.querySelector('.b-evrow[aria-current="true"]') as HTMLElement | null)?.scrollIntoView?.({ block: "nearest" }); }, [selected, events.length]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="b-page b-invest" data-inspector={inspectorOpen && selected ? "open" : "closed"}>
      <ListPortal label={t("b.inv.listLabel")}>
        <div className="b-filters">
          <label className="b-searchbox"><Search width={14} height={14} aria-hidden="true" /><input className="v3-input" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("b.inv.search")} aria-label={t("b.inv.search")} /></label>
          <div className="b-filterrow">
            <select className="v3-select" aria-label={t("b.inv.f.decision")} value={decision} onChange={(e) => setDecision(e.target.value)}><option value="">{t("b.inv.f.decision")}</option><option value="DENY">{t("state.deny")}</option><option value="WARN">{t("state.hold_warn")}</option><option value="ALLOW">{t("state.allow")}</option></select>
            <select className="v3-select" aria-label={t("b.inv.f.direction")} value={dir} onChange={(e) => setDir(e.target.value)}><option value="">{t("b.inv.f.direction")}</option><option value="REQUEST">{t("dir.request")}</option><option value="RESPONSE">{t("dir.response")}</option></select>
            <select className="v3-select" aria-label={t("b.inv.f.category")} value={cat} onChange={(e) => setCat(e.target.value)}><option value="">{t("b.inv.f.category")}</option>{cats.map((c) => <option key={c} value={c}>{c}</option>)}</select>
          </div>
        </div>
        {act.error && <ErrorState message={act.error} onRetry={act.reload} />}
        {act.loading && !raw.length && <Loading rows={6} />}
        <ul className="b-evlist">
          {events.map((e) => (
            <li key={e.id}><button type="button" className="b-evrow" aria-current={selected === e.id ? "true" : undefined} onClick={() => { go(e.id); setInspectorOpen(true); }}>
              <StatusBadge info={e.state} iconOnly /><span className="v3-mono b-ellipsis">{e.host}</span><span className="v3-mono v3-muted">{e.method}</span>
              <span className="t-caption v3-secondary b-ellipsis b-evrow__r">{e.reasons[0] ? reasonText(locale, e.reasons[0]) : outcomeText(locale, e.outcome)}</span><span className="v3-mono v3-muted b-evrow__l">{e.latencyMs.toFixed(1)}</span></button></li>
          ))}
        </ul>
        {!act.loading && !events.length && !act.error && <p className="t-caption v3-muted b-pad">{t("b.inv.none")}</p>}
        <p className="t-caption v3-muted b-pad"><Kbd>j</Kbd> <Kbd>k</Kbd> · <Kbd>Enter</Kbd> · <Kbd>Esc</Kbd></p>
      </ListPortal>

      <div className="b-invest__center">
        <header className="b-pagehead"><div><h1 className="t-page-title">{t(page === "activity" ? "nav.activity" : "nav.investigation")}</h1><p className="t-body-small v3-secondary">{t("b.inv.desc")}</p></div>{selected && <button type="button" className="v3-btn b-btn-sm b-pagehead__btn" aria-pressed={inspectorOpen} onClick={() => setInspectorOpen((v) => !v)}>{t("b.inv.details")}</button>}</header>
        {!selected && !act.loading && <EmptyState title={t("b.inv.selectTitle")} detail={t("b.inv.selectDetail")} />}
        {selected && detail.loading && !detail.data && <Loading rows={5} />}
        {selected && detail.error && <ErrorState message={detail.error} onRetry={detail.reload} />}
        {detail.data && <Timeline ev={detail.data.event} norm={detail.data.norm} trace={detail.data.trace} />}
        {selected && !detail.loading && !detail.error && detail.data === null && <EmptyState title={t("b.inv.notFound")} />}
      </div>
      {selected && inspectorOpen && <EventInspector key={selected} eventId={selected} onClose={() => setInspectorOpen(false)} />}
    </div>
  );
}

/** Vertical decision timeline: Observed → Assessed → Decided → Dispatched/Withheld → Coverage, then real stage spans when they exist. */
function Timeline({ ev, norm, trace }: { ev: any; norm: NormEvent; trace: any | null }) {
  const t = useT(); const { locale } = useV3();
  const cov = coverageState(ev.inspection_coverage); const outSt = outcomeState(ev.execution_outcome);
  const spans: any[] = Array.isArray(trace?.spans) ? trace.spans : [];
  const total = Number(trace?.total_ms) || spans.reduce((a, s) => a + Number(s.duration_ms || 0), 0);
  const steps: { id: string; title: string; body: React.ReactNode }[] = [
    { id: "observed", title: t("b.inv.s.observed"), body: (
      <div className="b-stepfacts"><span className="v3-mono">{ev.http_method}</span><span className="v3-mono b-strong">{ev.canonical_host}</span><span className="t-caption v3-muted">{absoluteTime(locale, ev.timestamp)}</span>
        {ev.status_code != null && <span className="t-caption v3-muted">HTTP {ev.status_code}</span>}{ev.content_type && <span className="v3-mono v3-muted">{ev.content_type}</span>}</div>) },
    { id: "assessed", title: t("b.inv.s.assessed"), body: (
      <div className="b-stepfacts"><span className="t-body-small">{t("b.inv.categories")}: <span className="v3-mono">{(ev.categories || []).join(", ") || t("common.none")}</span></span>
        <span className="t-body-small">{ev.model_invoked ? t("b.insp.modelYes", { v: ev.model_version || "—" }) : t("b.insp.modelNo")}</span>
        <span className="t-body-small">{ev.cache_hit ? t("b.inv.cacheHit") : t("b.inv.cacheMiss")}</span></div>) },
    { id: "decided", title: t("b.inv.s.decided"), body: (
      <>
        <div className="b-decrow"><span className="t-caption v3-muted b-decrow__k">{t("dir.request")}</span><StatusBadge info={decisionState(ev.request_decision)} /></div>
        <div className="b-decrow"><span className="t-caption v3-muted b-decrow__k">{t("dir.response")}</span>{ev.response_decision ? <StatusBadge info={decisionState(ev.response_decision)} /> : <span className="t-caption v3-muted">{t("b.inv.noResponseDecision")}</span>}</div>
        <ul className="b-list">{reasonCodes(ev).map((c) => <li key={c}><span className="t-body-small">{reasonText(locale, c)}</span> <span className="v3-mono v3-muted">{c}</span></li>)}</ul>
        {matchedRuleIds(ev).length > 0 && <div className="t-caption v3-muted">{t("b.insp.rules")}: <span className="v3-mono">{matchedRuleIds(ev).join(", ")}</span></div>}
      </>) },
    { id: "dispatched", title: ev.execution_outcome === "WITHHELD_FROM_CLIENT" ? t("b.inv.s.withheld") : t("b.inv.s.dispatched"), body: (
      <div className="b-stepfacts"><span className="t-body">{outcomeText(locale, ev.execution_outcome)}</span>{outSt && <StatusBadge info={outSt} />}<span className="v3-mono v3-muted">{norm.latencyMs.toFixed(2)} ms</span></div>) },
    { id: "coverage", title: t("b.inv.s.coverage"), body: <div className="b-stepfacts">{ev.inspection_coverage ? <span className="t-body-small">{t(`coverage.${ev.inspection_coverage}`)}</span> : <span className="t-caption v3-muted">{t("common.notReported")}</span>}{cov && <StatusBadge info={cov} />}</div> },
  ];
  return (
    <>
      <ol className="b-steps" aria-label={t("b.inv.timeline")}>
        {steps.map((s, i) => <li key={s.id} className="b-step"><span className="b-step__n" aria-hidden="true">{i + 1}</span><div className="b-step__body"><h2 className="t-subsection">{s.title}</h2>{s.body}</div></li>)}
      </ol>
      <section className="b-spans" aria-labelledby="b-spans-h">
        <h2 id="b-spans-h" className="t-subsection">{t("b.inv.spans")}</h2>
        {spans.length === 0 ? <p className="t-body-small v3-muted">{t("b.inv.noSpans")}</p> : (
          <ul className="b-waterfall">{spans.map((s, i) => { const w = total > 0 ? Math.max(2, (Number(s.duration_ms || 0) / total) * 100) : 2; return (
            <li key={i}><span className="v3-mono b-wf__name">{s.stage}</span><span className="b-wf__track" aria-hidden="true"><span className="b-wf__bar" style={{ width: `${w}%` }} /></span><span className="v3-mono v3-muted b-wf__ms">{Number(s.duration_ms || 0).toFixed(3)} ms</span><span className="t-caption v3-muted">{s.status}</span></li>); })}</ul>)}
      </section>
      <span className="v3-visually-hidden">{clockTime(ev.timestamp)}</span>
    </>
  );
}
