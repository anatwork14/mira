import React from "react";
import type { ColumnDef, RowData } from "@tanstack/react-table";
import type { NormCase } from "../data";
import { StatusBadge } from "../components/StatusBadge";
import { epistemicState, reviewState, trustState, SEVERITY } from "../state";
import { outcomeText, reasonText } from "../i18n";
import { relAbs } from "./common";
import type { Locale } from "../types";

/** Selection state is read from table.options.meta at render time (never from a column-def closure), so rapid clicks cannot act on stale state. */
export interface InboxMeta { picked: Set<string>; update: (f: (prev: Set<string>) => Set<string>) => void; allIds: string[]; }
declare module "@tanstack/react-table" { interface TableMeta<TData extends RowData> { inbox?: InboxMeta; } }

/** TanStack column definitions for the Inbox triage table (spec B.5): State · Destination · Finding · Label · Outcomes · Events · Trust · Review · Last seen. */
export function createColumnDef(t: (k: string, v?: Record<string, string | number>) => string, locale: Locale): ColumnDef<NormCase>[] {
  return [
    { id: "select", enableSorting: false,
      header: ({ table }) => { const m = table.options.meta!.inbox!; const all = m.allIds; return <input type="checkbox" aria-label={t("b.inbox.selectAll")} checked={all.length > 0 && all.every((id) => m.picked.has(id))} onChange={(e) => { const on = e.target.checked; m.update(() => (on ? new Set(all) : new Set())); }} />; },
      cell: ({ row, table }) => { const m = table.options.meta!.inbox!; const id = row.original.id; return <input type="checkbox" aria-label={t("b.inbox.selectRow", { name: row.original.scope })} checked={m.picked.has(id)} onChange={(e) => { const on = e.target.checked; m.update((prev) => { const n = new Set(prev); if (on) n.add(id); else n.delete(id); return n; }); }} />; } },
    { id: "state", header: t("b.inbox.col.state"), accessorFn: (c) => SEVERITY[c.worst.state], cell: ({ row }) => <StatusBadge info={row.original.worst} /> },
    { id: "scope", header: t("b.inbox.col.destination"), accessorFn: (c) => c.scope, cell: ({ row }) => <span className="v3-mono">{row.original.scope}</span> },
    { id: "finding", header: t("b.inbox.col.finding"), accessorFn: (c) => c.findings[0] ?? "", cell: ({ row }) => { const f = row.original.findings; return <span className="t-body-small">{f[0] ? reasonText(locale, f[0]) : "—"}{f.length > 1 && <span className="v3-muted"> +{f.length - 1}</span>}</span>; } },
    { id: "label", header: t("b.inbox.col.label"), accessorFn: (c) => c.epistemic ?? "", cell: ({ row }) => <StatusBadge info={epistemicState(row.original.epistemic)} /> },
    { id: "outcomes", header: t("b.inbox.col.outcomes"), enableSorting: false, cell: ({ row }) => <span className="t-caption v3-secondary">{row.original.outcomes.map((o) => outcomeText(locale, o)).join(" · ") || "—"}</span> },
    { id: "events", header: t("b.inbox.col.events"), accessorFn: (c) => c.eventCount, cell: ({ row }) => <span className="v3-num">{row.original.eventCount}</span> },
    { id: "trust", header: t("b.inbox.col.trust"), accessorFn: (c) => c.trustContext ?? "", cell: ({ row }) => (row.original.trustContext ? <StatusBadge info={trustState(row.original.trustContext)} /> : <span className="t-caption v3-muted">—</span>) },
    { id: "review", header: t("b.inbox.col.review"), accessorFn: (c) => c.review, cell: ({ row }) => <StatusBadge info={reviewState(row.original.review)} /> },
    { id: "lastSeen", header: t("b.inbox.col.last"), accessorFn: (c) => c.lastSeen || 0, cell: ({ row }) => <span className="t-caption v3-muted">{relAbs(locale, row.original.lastSeen)}</span> },
  ];
}
