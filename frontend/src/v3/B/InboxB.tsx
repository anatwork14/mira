import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createColumnDef } from "./inboxColumns";
import { flexRender, getCoreRowModel, getPaginationRowModel, getSortedRowModel, useReactTable, type SortingState } from "@tanstack/react-table";
import { ArrowDown, ArrowUp, ChevronsUpDown } from "lucide-react";
import type { InboxPageProps } from "../types";
import { useT, useV3 } from "../context";
import { useInbox, type NormCase } from "../data";
import { StatusBadge } from "../components/StatusBadge";
import { Dialog } from "../components/Dialog";
import { EmptyState, ErrorState, Loading, useToast } from "../components/Feedback";
import { reviewState, trustState, epistemicState, decisionState } from "../state";
import { outcomeText, reasonText } from "../i18n";
import { absoluteTime, clockTime } from "../time";
import { Inspector, Kbd, KV, ListPortal, Section, Tabs, useBKeys, relAbs } from "./common";
import "./strings";

type Filter = "pending-review" | "resolved" | "rejected" | "all";
type ITab = "timeline" | "evidence" | "next";
const PAGE_SIZE = 50;
const EMPTY: NormCase[] = [];   // stable identity: `inbox.data || []` made a new array every render, which TanStack saw as new data (auto page reset) => render loop while loading

export default function InboxB({ navigate, caseId, locale }: InboxPageProps) {
  const t = useT(); const toast = useToast(); const { preset } = useV3(); void preset;
  const inbox = useInbox(); const all = inbox.data ?? EMPTY;
  const [filter, setFilter] = useState<Filter>("pending-review");
  const [sorting, setSorting] = useState<SortingState>([{ id: "lastSeen", desc: true }]);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [cursor, setCursor] = useState<string | undefined>(caseId);
  const [tab, setTab] = useState<ITab>("timeline");
  const [dismissFor, setDismissFor] = useState<NormCase | null>(null); const [reason, setReason] = useState("");
  const [fails, setFails] = useState<{ id: string; scope: string; error: string }[]>([]);
  const [busy, setBusy] = useState(false);

  const counts = useMemo(() => ({ "pending-review": all.filter((c) => c.review === "pending-review").length, resolved: all.filter((c) => c.review === "resolved").length, rejected: all.filter((c) => c.review === "rejected").length, all: all.length }), [all]);
  const rows = useMemo(() => (filter === "all" ? all : all.filter((c) => c.review === filter)), [all, filter]);
  useEffect(() => { if (caseId) setCursor(caseId); }, [caseId]);
  const open = caseId ? all.find((c) => c.id === caseId) : undefined;
  const target = open ?? all.find((c) => c.id === cursor);

  // Column defs must keep a STABLE identity: a new cell-renderer function every render makes TanStack remount every cell (checkboxes lose focus).
  const tRef = useRef(t); tRef.current = t; const stableT = useCallback((k: string, v?: Record<string, string | number>) => tRef.current(k, v), []);
  const columns = useMemo(() => createColumnDef(stableT, locale), [stableT, locale]);
  const table = useReactTable({ data: rows, columns, state: { sorting }, onSortingChange: setSorting, getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel(), getPaginationRowModel: getPaginationRowModel(), autoResetPageIndex: false, initialState: { pagination: { pageSize: PAGE_SIZE } }, getRowId: (r) => r.id, meta: { inbox: { picked, update: setPicked, allIds: rows.map((r) => r.id) } } });
  useEffect(() => { table.setPageIndex(0); }, [filter]); // eslint-disable-line react-hooks/exhaustive-deps

  const sortedIds = table.getRowModel().rows.map((r) => r.original.id);
  const doReview = async (c: NormCase, status: "pending-review" | "resolved") => { try { await inbox.review(c.id, status); toast.push(t("b.inbox.recorded")); } catch (e: any) { toast.push(`${t("common.error.load")} ${e?.message ?? ""}`, "error"); } };
  const askDismiss = (c: NormCase) => { setReason(t("b.inbox.defaultReason")); setDismissFor(c); };
  const confirmDismiss = async () => { if (!dismissFor) return; const c = dismissFor; setDismissFor(null); try { await inbox.dismiss(c, reason.trim() || t("b.inbox.defaultReason")); toast.push(t("b.inbox.recorded")); } catch (e: any) { toast.push(`${t("common.error.load")} ${e?.message ?? ""}`, "error"); } };
  const bulkResolve = async () => {
    setBusy(true); const failed: typeof fails = [];
    for (const id of [...picked]) { const c = all.find((x) => x.id === id); try { await inbox.review(id, "resolved"); } catch (e: any) { failed.push({ id, scope: c?.scope ?? id, error: e?.message ?? "error" }); } }
    setBusy(false); setPicked(new Set(failed.map((f) => f.id))); setFails(failed); toast.push(failed.length ? t("b.inbox.bulkPartial", { n: failed.length }) : t("b.inbox.recorded"), failed.length ? "error" : "ok");
  };

  useBKeys((k) => {
    if (dismissFor) return;
    if (k === "j" || k === "k") { if (!sortedIds.length) return; const i = cursor ? sortedIds.indexOf(cursor) : -1; setCursor(sortedIds[k === "j" ? Math.min(sortedIds.length - 1, i + 1) : Math.max(0, i <= 0 ? 0 : i - 1)]); }
    else if (k === "Enter" && cursor) navigate({ page: "inbox", caseId: cursor });
    else if (k === "Escape" && caseId) navigate({ page: "inbox" });
    else if (target && k === "r") void doReview(target, "resolved");
    else if (target && k === "o") void doReview(target, "pending-review");
    else if (target && k === "f") askDismiss(target);
  });

  const chip = (f: Filter, label: string) => <button key={f} type="button" className="b-chip" aria-pressed={filter === f} onClick={() => setFilter(f)}>{label} <span className="v3-num">{counts[f]}</span></button>;
  const select = (id: string) => { setCursor(id); navigate({ page: "inbox", caseId: id }); };

  useEffect(() => { (document.querySelector('.b-caserow[aria-current="true"]') as HTMLElement | null)?.scrollIntoView?.({ block: "nearest" }); }, [cursor, rows.length]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="b-page b-inbox" data-inspector={open ? "open" : "closed"}>
      <ListPortal label={t("b.inbox.listLabel")}>
        <div className="b-chips" role="group" aria-label={t("b.inbox.filter")}>{chip("pending-review", t("review.pending-review"))}{chip("resolved", t("review.resolved"))}{chip("rejected", t("b.inbox.dismissed"))}{chip("all", t("b.inbox.all"))}</div>
        <ul className="b-caselist">
          {rows.map((c) => (
            <li key={c.id}>
              <button type="button" className="b-caserow" aria-current={cursor === c.id ? "true" : undefined} data-open={caseId === c.id} onClick={() => select(c.id)}>
                <span className="b-caserow__l1"><StatusBadge info={c.worst} iconOnly /><span className="v3-mono b-ellipsis">{c.scope}</span></span>
                <span className="b-caserow__l2 t-caption v3-muted"><span className="b-ellipsis">{c.findings[0] ? reasonText(locale, c.findings[0]) : "—"}</span><span>{relAbs(locale, c.lastSeen)}</span></span>
              </button>
            </li>
          ))}
        </ul>
        {!inbox.loading && rows.length === 0 && <p className="t-caption v3-muted b-pad">{t("b.inbox.emptyList")}</p>}
      </ListPortal>

      <div className="b-inbox__main">
        <header className="b-pagehead"><div><h1 className="t-page-title">{t("nav.inbox")}</h1><p className="t-body-small v3-secondary">{t("b.inbox.desc")}</p></div></header>
        {inbox.error && <ErrorState message={inbox.error} onRetry={inbox.reload} />}
        {inbox.loading && !inbox.data && <Loading rows={5} />}
        {fails.length > 0 && (
          <div className="b-fails" role="alert"><div className="t-subsection">{t("b.inbox.bulkPartial", { n: fails.length })}</div>
            <ul>{fails.map((f) => <li key={f.id} className="t-caption"><span className="v3-mono">{f.scope}</span> — {f.error}</li>)}</ul>
            <button type="button" className="v3-btn b-btn-sm" onClick={() => setFails([])}>{t("common.close")}</button></div>
        )}
        <div className="b-bulkbar" role="toolbar" aria-label={t("b.inbox.bulk")}>
          <span className="t-caption v3-muted">{t("b.inbox.selected", { n: picked.size })}</span>
          <button type="button" className="v3-btn b-btn-sm" disabled={picked.size === 0 || busy} onClick={() => void bulkResolve()}>{t("b.inbox.markResolved")}</button>
          {picked.size > 0 && <button type="button" className="v3-btn b-btn-sm" onClick={() => setPicked(new Set())}>{t("b.inbox.clearSel")}</button>}
        </div>
        {!inbox.loading && inbox.data && rows.length === 0 ? <EmptyState title={t("b.inbox.emptyTitle")} detail={t("b.inbox.emptyDetail")} /> : (
          <div className="b-tablewrap b-tablewrap--tall">
            <table className="b-table b-table--sticky b-inboxtable">
              <thead>{table.getHeaderGroups().map((hg) => <tr key={hg.id}>{hg.headers.map((h) => {
                const s = h.column.getIsSorted(); const can = h.column.getCanSort();
                return <th key={h.id} scope="col" aria-sort={s === "asc" ? "ascending" : s === "desc" ? "descending" : can ? "none" : undefined}>
                  {h.isPlaceholder ? null : can ? <button type="button" className="b-thbtn" onClick={h.column.getToggleSortingHandler()}>{flexRender(h.column.columnDef.header, h.getContext())}{s === "asc" ? <ArrowUp width={12} height={12} aria-hidden="true" /> : s === "desc" ? <ArrowDown width={12} height={12} aria-hidden="true" /> : <ChevronsUpDown width={12} height={12} aria-hidden="true" className="v3-muted" />}</button> : flexRender(h.column.columnDef.header, h.getContext())}</th>;
              })}</tr>)}</thead>
              <tbody>{table.getRowModel().rows.map((r) => (
                <tr key={r.id} data-cursor={cursor === r.original.id} data-open={caseId === r.original.id} onClick={(e) => { if ((e.target as HTMLElement).closest("input,button,a")) return; select(r.original.id); }}>
                  {r.getVisibleCells().map((c) => <td key={c.id}>{flexRender(c.column.columnDef.cell, c.getContext())}</td>)}
                </tr>))}</tbody>
            </table>
          </div>
        )}
        {table.getPageCount() > 1 && (
          <nav className="b-pager" aria-label={t("b.inbox.pager")}>
            <button type="button" className="v3-btn b-btn-sm" disabled={!table.getCanPreviousPage()} onClick={() => table.previousPage()}>{t("b.inbox.prev")}</button>
            <span className="t-caption v3-muted v3-num">{t("b.inbox.page", { n: table.getState().pagination.pageIndex + 1, total: table.getPageCount() })}</span>
            <button type="button" className="v3-btn b-btn-sm" disabled={!table.getCanNextPage()} onClick={() => table.nextPage()}>{t("b.inbox.next")}</button>
          </nav>
        )}
      </div>

      {open && (
        <Inspector label={t("b.inbox.inspector")} onClose={() => navigate({ page: "inbox" })} title={<span className="v3-mono">{open.scope}</span>} subtitle={<StatusBadge info={reviewState(open.review)} />}
          footer={<>
            <button type="button" className="v3-btn b-btn-sm" data-variant="primary" disabled={open.review === "resolved"} onClick={() => void doReview(open, "resolved")}>{t("b.inbox.markResolved")} <Kbd>R</Kbd></button>
            <button type="button" className="v3-btn b-btn-sm" disabled={open.review === "rejected"} onClick={() => askDismiss(open)}>{t("b.inbox.dismissFp")} <Kbd>F</Kbd></button>
            <button type="button" className="v3-btn b-btn-sm" disabled={open.review === "pending-review"} onClick={() => void doReview(open, "pending-review")}>{t("b.inbox.reopen")} <Kbd>O</Kbd></button>
          </>}>
          <Tabs tabs={[{ id: "timeline" as ITab, label: t("b.inbox.tab.timeline") }, { id: "evidence" as ITab, label: t("b.inbox.tab.evidence") }, { id: "next" as ITab, label: t("b.inbox.tab.next") }]} value={tab} onChange={setTab} label={t("b.inbox.inspector")} />
          <div role="tabpanel" className="b-tabpanel">
            {tab === "timeline" && (
              <ol className="b-timeline" aria-label={t("b.inbox.tab.timeline")}>
                {open.timeline.map((e: any, i: number) => (
                  <li key={i} className="b-tlrow"><span className="v3-mono v3-muted">{clockTime(e.timestamp)}</span><span className="v3-mono">{e.method}</span>
                    <StatusBadge info={decisionOf(e)} iconOnly /><span className="t-caption b-ellipsis">{outcomeText(locale, e.outcome)}</span>
                    <span className="t-caption v3-muted b-ellipsis" title={(e.reasons || []).join(", ")}>{(e.reasons || []).map((c: string) => reasonText(locale, c)).join(" · ")}</span></li>
                ))}
              </ol>
            )}
            {tab === "evidence" && (
              <Section title={t("b.inbox.tab.evidence")}>
                {open.evidenceIds.length === 0 ? <p className="t-body-small v3-secondary">{t("b.inbox.noEvidence")}</p> : <ul className="b-list">{open.evidenceIds.map((id) => <li key={id} className="v3-mono">{id}</li>)}</ul>}
                <KV rows={[{ k: t("b.inbox.policyVersion"), v: open.policyVersion || "—", mono: true }, { k: t("b.inbox.label"), v: <StatusBadge info={epistemicState(open.epistemic)} /> }, { k: t("b.inbox.trust"), v: open.trustContext ? <StatusBadge info={trustState(open.trustContext)} /> : t("common.notReported") },
                  { k: t("b.inbox.firstSeen"), v: absoluteTime(locale, open.firstSeen) }, { k: t("b.inbox.lastSeen"), v: absoluteTime(locale, open.lastSeen) }]} />
              </Section>
            )}
            {tab === "next" && <Section title={t("b.inbox.tab.next")}><p className="t-body">{open.nextStep || t("common.none")}</p><p className="t-caption v3-muted">{t("b.inbox.policyUnchanged")}</p></Section>}
          </div>
        </Inspector>
      )}

      <Dialog open={!!dismissFor} onClose={() => setDismissFor(null)} title={t("b.inbox.dismissFp")} width={480}
        footer={<><button type="button" className="v3-btn" onClick={() => setDismissFor(null)}>{t("common.cancel")}</button><button type="button" className="v3-btn" data-variant="primary" onClick={() => void confirmDismiss()}>{t("b.inbox.confirmDismiss")}</button></>}>
        <p className="t-body-small v3-secondary">{t("b.inbox.dismissExplain")}</p>
        <label className="t-label" htmlFor="b-dismiss-reason">{t("b.inbox.reason")}</label>
        <textarea id="b-dismiss-reason" className="v3-input b-textarea" rows={3} value={reason} onChange={(e) => setReason(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) void confirmDismiss(); }} />
      </Dialog>
    </div>
  );
}

function decisionOf(e: any) { return decisionState(e.response_decision ?? e.request_decision); }
