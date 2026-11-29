import React, { useId } from "react";
import { useV3, useT } from "../context";
import { StatusBadge } from "../components/StatusBadge";
import { STATE_ICON, type StateInfo } from "../state";
import type { StateId } from "../types";
import { absoluteTime, relativeTime } from "../time";

/** Ad-hoc badge with an explicit label (e.g. "Not reported to the Hub"). */
export function Tag({ state, label }: { state: StateId; label: string }) {
  const info: StateInfo = { state, labelKey: "", icon: STATE_ICON[state] };
  return <StatusBadge info={info} label={label} />;
}

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: React.ReactNode }) {
  return (
    <div className="a-pagehead">
      <div>
        <h1 className="t-page-title">{title}</h1>
        {description && <p className="t-body v3-secondary a-pagehead__desc">{description}</p>}
      </div>
      {actions && <div className="a-pagehead__actions">{actions}</div>}
    </div>
  );
}

export function Section({ id, title, aside, children }: { id: string; title: string; aside?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="a-section" aria-labelledby={`${id}-h`}>
      <div className="a-section__head"><h2 id={`${id}-h`} className="t-section-title">{title}</h2>{aside && <div className="a-section__aside">{aside}</div>}</div>
      {children}
    </section>
  );
}

export function Dl({ items }: { items: Array<[string, React.ReactNode]> }) {
  return <dl className="a-dl">{items.map(([k, v]) => (<React.Fragment key={k}><dt className="t-label v3-muted">{k}</dt><dd className="t-body-small">{v}</dd></React.Fragment>))}</dl>;
}

export function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (p: number) => void }) {
  const t = useT();
  if (pages <= 1) return null;
  return (
    <nav className="a-pager" aria-label={t("a.pager.label")}>
      <button type="button" className="v3-btn" disabled={page <= 1} onClick={() => onPage(page - 1)}>{t("a.pager.prev")}</button>
      <span className="t-body-small v3-secondary v3-num" aria-live="polite">{t("a.pager.of", { page, pages })}</span>
      <button type="button" className="v3-btn" disabled={page >= pages} onClick={() => onPage(page + 1)}>{t("a.pager.next")}</button>
    </nav>
  );
}

export function useTime() {
  const { locale } = useV3();
  return { rel: (ts: unknown) => relativeTime(locale, ts), abs: (ts: unknown) => absoluteTime(locale, ts) };
}
export const PAGE_SIZE = 25;
export function paginate<T>(rows: T[], page: number): { rows: T[]; pages: number; page: number } {
  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE)); const p = Math.min(Math.max(1, page), pages);
  return { rows: rows.slice((p - 1) * PAGE_SIZE, p * PAGE_SIZE), pages, page: p };
}
/** Plain-language sentence for known backend error detail codes; the raw code is always shown too. */
export function plainApiError(t: (k: string) => string, status: number | null, detail: string): string {
  if (detail === "MANDATORY_PROHIBITION_CANNOT_BE_OVERRIDDEN") return t("a.err.mandatory");
  if (detail === "APPROVAL_NOT_FOUND") return t("a.err.notfound");
  if (status === 401) return t("a.err.token");
  if (detail === "Failed to fetch") return t("a.err.network");
  return t("a.err.generic");
}

/** Labelled input. The hint is NOT part of the label (so the accessible name stays short) and is linked with aria-describedby. */
export function Field({ label, hint, type = "text", value, onChange }: { label: string; hint?: string; type?: string; value: string; onChange: (v: string) => void }) {
  const id = useId(); const hid = `${id}-hint`;
  return (
    <div className="a-field">
      <label htmlFor={id} className="t-label">{label}</label>
      <input id={id} className="v3-input" type={type} autoComplete="off" value={value} aria-describedby={hint ? hid : undefined} onChange={(e) => onChange(e.target.value)} />
      {hint && <span id={hid} className="t-caption v3-muted">{hint}</span>}
    </div>
  );
}

/** Findings are reason codes in arrival order; lead with the most significant (DENY, then WARN, then everything else, ALLOW last). Presentation only. */
export function sortFindings(codes: string[]): string[] {
  const rank = (c: string) => (c.startsWith("DENY") ? 0 : c.startsWith("WARN") ? 1 : c.startsWith("ALLOW") ? 3 : 2);
  return [...codes].sort((a, b) => rank(a) - rank(b));
}
