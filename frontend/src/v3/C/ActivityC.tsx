import React, { useEffect, useState } from "react";
import "./strings";
import type { EventPageProps } from "../types";
import { t3 } from "../i18n";
import { useActivity } from "../data";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { outcomeText } from "../i18n";
import { PageHeader } from "./PageHeader";
import { EventSentence } from "./OverviewC";
import { clearActivityQuery, peekActivityQuery } from "./util";

/** Activity list for direction C (own light list so a host can be pre-filled from the palette / "See related activity"). Opening an event goes to the investigation story. */
export default function ActivityC({ navigate, locale, eventId }: EventPageProps) {
  const T = (k: string) => t3(locale, k);
  const [q, setQ] = useState(() => peekActivityQuery()); const [debounced, setDebounced] = useState(q); const [decision, setDecision] = useState(""); const [limit, setLimit] = useState(25);
  useEffect(() => { const id = window.setTimeout(() => setDebounced(q), 300); return () => window.clearTimeout(id); }, [q]);
  useEffect(() => { clearActivityQuery(); }, []);
  useEffect(() => { if (eventId) navigate({ page: "investigation", eventId }); }, [eventId, navigate]);
  // /api/activity filters AFTER taking the newest `limit` events, so with a filter we fetch the maximum and page client-side.
  const filtering = !!(debounced || decision);
  const a = useActivity(filtering ? 500 : limit, debounced, decision);
  const shown = a.data ? a.data.slice(0, limit) : null;
  return (
    <>
      <PageHeader title={T("c.activity.title")} lead={T("c.activity.lead")} />
      <div className="c-filters">
        <input className="v3-input" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={T("c.activity.search")} aria-label={T("c.activity.search")} />
        <select className="v3-select" value={decision} onChange={(e) => setDecision(e.target.value)} aria-label={T("c.activity.decision")}>
          <option value="">{T("c.activity.all")}</option><option value="ALLOW">{T("state.allow")}</option><option value="WARN">{T("state.hold")}</option><option value="DENY">{T("state.deny")}</option></select>
      </div>
      {a.loading && !a.data && <Loading rows={6} />}
      {a.error && !a.data && <ErrorState message={a.error} onRetry={a.reload} />}
      {shown && (shown.length === 0 ? <EmptyState title={T("c.activity.empty")} /> : (
        <ul className="c-actrows">{shown.map((ev) => (
          <li key={ev.id} className="c-actrow"><StatusBadge info={ev.state} iconOnly />
            <div className="c-actrow__text"><p className="t-body"><EventSentence ev={ev} locale={locale} /></p><p className="t-caption v3-muted">{outcomeText(locale, ev.outcome)}{ev.reasons[0] && <> · <span className="v3-mono">{ev.reasons[0]}</span></>}</p></div>
            <button type="button" className="c-linkbtn t-label" onClick={() => navigate({ page: "investigation", eventId: ev.id })} aria-label={`${T("c.act.open")}: ${ev.host}`}>{T("c.act.open")}</button></li>))}</ul>))}
      {a.data && (filtering ? a.data.length > limit : a.data.length >= limit) && limit < 500 && <button type="button" className="v3-btn" style={{ justifySelf: "start" }} onClick={() => setLimit((n) => n + 25)}>{T("common.showMore")}</button>}
    </>
  );
}
