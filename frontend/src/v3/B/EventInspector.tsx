import React, { useState } from "react";
import { useT, useV3 } from "../context";
import { useEvent } from "../data";
import { StatusBadge } from "../components/StatusBadge";
import { ErrorState, Loading } from "../components/Feedback";
import { coverageState, eventState } from "../state";
import { outcomeText, reasonText } from "../i18n";
import { absoluteTime } from "../time";
import { reasonCodes, matchedRuleIds } from "../../lib/events";
import { CopyButton, Inspector, KV, Section, Tabs } from "./common";

type Tab = "evidence" | "policy" | "next" | "raw";

/** Right inspector for one event (used by Overview's live stream and by the Investigation panes). */
export default function EventInspector({ eventId, onClose }: { eventId: string; onClose: () => void }) {
  const t = useT(); const { locale, preset, navigate } = useV3();
  const d = useEvent(eventId); const [tab, setTab] = useState<Tab>("evidence");
  const personal = preset === "personal";
  const tabs: { id: Tab; label: string }[] = [{ id: "evidence", label: t("b.insp.evidence") }, { id: "policy", label: t("b.insp.policy") }, { id: "next", label: t("b.insp.next") }, ...(personal ? [] : [{ id: "raw" as Tab, label: t("b.insp.raw") }])];
  const ev = d.data?.event;
  return (
    <Inspector label={t("b.insp.label")} onClose={onClose} title={ev?.canonical_host ?? eventId} subtitle={<span className="v3-mono">{eventId}</span>}>
      {d.loading && !ev && <Loading rows={3} />}
      {d.error && <ErrorState message={d.error} onRetry={d.reload} />}
      {ev && (
        <>
          <div className="b-inspector__badges"><StatusBadge info={eventState(ev)} /></div>
          <Tabs tabs={tabs} value={tab} onChange={setTab} label={t("b.insp.label")} />
          <div role="tabpanel" className="b-tabpanel">
            {tab === "evidence" && (
              <Section title={t("b.insp.evidence")}>
                {(ev.evidence_ids || []).length === 0
                  ? <p className="t-body-small v3-secondary">{t("b.insp.noEvidence")}</p>
                  : <ul className="b-list">{(ev.evidence_ids as string[]).map((id) => <li key={id}><button type="button" className="v3-link v3-mono" onClick={() => navigate({ page: "knowledge" })}>{id}</button></li>)}</ul>}
                <KV rows={[
                  { k: t("b.insp.model"), v: ev.model_invoked ? t("b.insp.modelYes", { v: ev.model_version || "—" }) : t("b.insp.modelNo") },
                  { k: t("b.insp.coverage"), v: ev.inspection_coverage ? t(`coverage.${ev.inspection_coverage}`) : "—" },
                ]} />
              </Section>
            )}
            {tab === "policy" && (
              <Section title={t("b.insp.policy")}>
                <ul className="b-list">{reasonCodes(ev).map((c) => <li key={c}><div className="t-body-small">{reasonText(locale, c)}</div><div className="v3-mono v3-muted">{c}</div></li>)}</ul>
                {reasonCodes(ev).length === 0 && <p className="t-body-small v3-muted">{t("common.none")}</p>}
                <KV rows={[{ k: t("b.insp.rules"), v: matchedRuleIds(ev).join(", ") || t("common.none"), mono: true }, { k: t("b.insp.categories"), v: (ev.categories || []).join(", ") || t("common.none"), mono: true }]} />
              </Section>
            )}
            {tab === "next" && (
              <Section title={t("b.insp.next")}>
                <p className="t-body">{ev.safe_resolution || t("b.insp.noNext")}</p>
                <KV rows={[{ k: t("b.insp.outcome"), v: outcomeText(locale, ev.execution_outcome) }, { k: t("b.insp.time"), v: absoluteTime(locale, ev.timestamp) }]} />
                {coverageState(ev.inspection_coverage) && <StatusBadge info={coverageState(ev.inspection_coverage)!} />}
              </Section>
            )}
            {tab === "raw" && !personal && (
              <Section title={t("b.insp.raw")}>
                <div className="b-rawhead"><span className="t-caption v3-muted">{t("b.insp.rawNote")}</span><CopyButton text={JSON.stringify(ev, null, 2)} label={t("b.insp.raw")} /></div>
                <pre className="b-raw v3-mono" tabIndex={0} aria-label={t("b.insp.raw")}>{JSON.stringify(ev, null, 2)}</pre>
              </Section>
            )}
          </div>
        </>
      )}
    </Inspector>
  );
}
