import React, { useMemo, useState } from "react";
import type { EventPageProps } from "../types";
import { useActivity } from "../data";
import { useT, useV3 } from "../context";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, ErrorState, Loading } from "../components/Feedback";
import { outcomeText, reasonText } from "../i18n";
import { clockTime } from "../time";
import { InvestigationDrawer } from "./InvestigationA";
import { PageHeader, Pager, paginate, useTime } from "./parts";

/** Activity (hairline list, 25 rows/page) + investigation drawer when `eventId` is set. Replaces the legacy table, whose row click opened a second drawer. */
export default function ActivityA({ eventId, navigate, preset }: EventPageProps) {
  const t = useT(); const { locale } = useV3(); const { rel } = useTime();
  const [decision, setDecision] = useState(""); const [text, setText] = useState(""); const [page, setPage] = useState(1);
  const a = useActivity(200, "", decision, 20000);
  const rows = useMemo(() => (a.data || []).filter((e) => !text.trim() || e.host.toLowerCase().includes(text.trim().toLowerCase()) || e.reasons.some((r) => r.toLowerCase().includes(text.trim().toLowerCase()))), [a.data, text]);
  const pg = paginate(rows, page);
  return (
    <>
      <PageHeader title={t("nav.activity")} description={t("nav.desc.activity")} />
      <div className="a-filters">
        <label className="a-inline"><span className="t-caption v3-muted">{t("a.act.filterText")}</span><input className="v3-input" type="search" value={text} placeholder={t("a.act.filterPlaceholder")} onChange={(e) => { setText(e.target.value); setPage(1); }} /></label>
        <label className="a-inline"><span className="t-caption v3-muted">{t("a.act.filterDecision")}</span>
          <select className="v3-select" value={decision} onChange={(e) => { setDecision(e.target.value); setPage(1); }}><option value="">{t("a.act.all")}</option><option value="ALLOW">{t("state.allow")}</option><option value="WARN">{t("state.hold")}</option><option value="DENY">{t("state.deny")}</option></select></label>
      </div>
      {a.loading && !a.data ? <Loading rows={6} /> : a.error && !a.data ? <ErrorState message={a.error} onRetry={a.reload} /> : rows.length === 0 ? <EmptyState title={t("a.act.empty")} detail={t("a.act.emptyHint")} /> : (
        <>
          <ul className="a-rows" aria-label={t("nav.activity")}>
            {pg.rows.map((e) => (
              <li key={e.id}><button type="button" className="a-row a-row--event a-rowbtn" onClick={() => navigate({ page: "activity", eventId: e.id })} aria-label={`${e.host} — ${t(e.state.labelKey)}`}>
                <span className="t-caption v3-muted v3-num" title={rel(e.time)}>{clockTime(e.time)}</span>
                <span className="t-body a-strong v3-mono">{e.method} {e.host}</span><StatusBadge info={e.state} />
                <span className="t-body-small v3-secondary">{outcomeText(locale, e.outcome)}</span>
                <span className="t-body-small v3-secondary">{e.reasons[0] ? reasonText(locale, e.reasons[0]) : "—"}</span></button></li>))}
          </ul>
          <Pager page={pg.page} pages={pg.pages} onPage={setPage} />
        </>
      )}
      {eventId && <InvestigationDrawer eventId={eventId} preset={preset} navigate={navigate} onClose={() => navigate({ page: "activity" })} />}
    </>
  );
}
