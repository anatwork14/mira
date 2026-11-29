import React from "react";

/** Page header (spec C.3): page-title + 1–2 sentence explanation + primary action on the right. */
export function PageHeader({ title, lead, action }: { title: string; lead?: string; action?: React.ReactNode }) {
  return (
    <header className="c-pagehead">
      <div className="c-pagehead__text"><h1 className="t-page-title">{title}</h1>{lead && <p className="t-body v3-secondary">{lead}</p>}</div>
      {action && <div className="c-pagehead__action">{action}</div>}
    </header>
  );
}
export function Panel({ title, children, id, className = "" }: { title?: React.ReactNode; children: React.ReactNode; id?: string; className?: string }) {
  return <section className={`c-panel ${className}`} aria-labelledby={title ? `${id}-h` : undefined}>{title && <h2 id={`${id}-h`} className="t-section-title c-panel__title">{title}</h2>}{children}</section>;
}
/** Un-boxed section (heading + content) so a screen keeps to ≤ 3 panels. */
export function Section({ title, id, right, children }: { title: React.ReactNode; id: string; right?: React.ReactNode; children: React.ReactNode }) {
  return <section className="c-section" aria-labelledby={`${id}-h`}><div className="c-section__head"><h2 id={`${id}-h`} className="t-section-title">{title}</h2>{right}</div>{children}</section>;
}
