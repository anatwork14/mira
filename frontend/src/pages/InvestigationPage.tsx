import React, { useEffect, useState } from "react";
import { PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen, Search } from "lucide-react";
import { api } from "../api";
import { EmptyState, ErrorBanner, LoadingSkeleton, StatusBadge } from "../components/DesignSystem";
import { effectiveDecision, eventDirection, matchedRuleIds, reasonCodes } from "../lib/events";

export default function InvestigationPage({
  initialEventId,
  onNavigateGraph,
}: {
  initialEventId?: string;
  onNavigateGraph?: (query: string) => void;
}) {
  const [events, setEvents] = useState<any[]>([]);
  const [traceIds, setTraceIds] = useState<Set<string>>(new Set());
  const [selectedId, setSelectedId] = useState<string>(initialEventId || "");
  const [detail, setDetail] = useState<any>(null);
  const [trace, setTrace] = useState<any>(null);
  const [query, setQuery] = useState("");
  const [leftOpen, setLeftOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(true);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const loadList = async () => {
    try {
      setErr("");
      setLoading(true);
      const [res, trRes] = await Promise.all([api.activity({ limit: "60" }), api.traces(60).catch(() => ({ traces: [] }))]);
      const list = res.events || [];
      setEvents(list);
      setTraceIds(new Set((trRes.traces || []).map((t: any) => t.trace_id || t.flow_id).filter(Boolean)));
      if (!selectedId && list.length > 0) {
        setSelectedId(list[0].event_id);
      }
    } catch (e: any) {
      setErr(e?.message || "Failed to load investigation events");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadList();
  }, []);

  useEffect(() => {
    if (initialEventId) setSelectedId(initialEventId);
  }, [initialEventId]);

  useEffect(() => {
    if (!selectedId) return;
    let active = true;
    Promise.all([
      api.eventDetail(selectedId).catch(() => null),
      traceIds.has(selectedId) ? api.traceDetail(selectedId).catch(() => null) : Promise.resolve(null),
    ]).then(([d, tr]) => {
      if (!active) return;
      setDetail(d);
      setTrace(tr);
    });
    return () => {
      active = false;
    };
  }, [selectedId, traceIds]);

  if (err) return <ErrorBanner error={err} onRetry={loadList} />;
  if (loading) return <LoadingSkeleton rows={6} />;

  const filtered = events.filter((e) => {
    if (!query.trim()) return true;
    const q = query.toLowerCase();
    return (
      (e.canonical_host || "").toLowerCase().includes(q) ||
      (effectiveDecision(e) || "").toLowerCase().includes(q) ||
      (e.event_id || "").toLowerCase().includes(q)
    );
  });

  const ev = detail?.event;
  const spans: any[] = trace?.spans || [];

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-2.5">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setLeftOpen((v) => !v)}
            aria-label={leftOpen ? "Collapse events panel" : "Expand events panel"}
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-1.5 text-xs"
          >
            {leftOpen ? <PanelLeftClose className="h-4 w-4" /> : <PanelLeftOpen className="h-4 w-4" />}
          </button>
          <span className="text-sm font-semibold">Connected Investigation Workspace</span>
          {selectedId && <span className="rounded bg-[var(--bg-elevated)] px-2 py-0.5 font-mono text-[11px] text-[var(--text-muted)]">{selectedId}</span>}
        </div>
        <button
          onClick={() => setRightOpen((v) => !v)}
          aria-label={rightOpen ? "Collapse evidence panel" : "Expand evidence panel"}
          className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-1.5 text-xs"
        >
          {rightOpen ? <PanelRightClose className="h-4 w-4" /> : <PanelRightOpen className="h-4 w-4" />}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left Panel: Filtered Related Events */}
        {leftOpen && (
          <section aria-label="Related events" className="lg:col-span-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 space-y-2.5">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[var(--text-muted)]" aria-hidden="true" />
              <input
                aria-label="Filter investigation events"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Host, decision, event ID..."
                className="w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-bg)] py-1.5 pl-8 pr-2 text-xs"
              />
            </div>
            <div className="max-h-[540px] space-y-1.5 overflow-y-auto">
              {filtered.length === 0 ? (
                <EmptyState title="No matching events" detail="Try clearing the filter." />
              ) : (
                filtered.map((item) => {
                  const active = item.event_id === selectedId;
                  return (
                    <button
                      key={item.event_id}
                      onClick={() => setSelectedId(item.event_id)}
                      className={`w-full rounded-lg border p-2.5 text-left text-xs transition-colors ${
                        active ? "border-[var(--accent)] bg-[var(--selection-bg)]" : "border-[var(--border-subtle)] bg-[var(--bg-elevated)] hover:border-[var(--border-strong)]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="truncate font-mono font-medium">{item.canonical_host}</span>
                        <StatusBadge status={effectiveDecision(item)} />
                      </div>
                      <div className="mt-1 flex justify-between text-[11px] text-[var(--text-muted)]">
                        <span>{item.http_method}</span>
                        <span className="tabular-nums">{Number(item.latency_ms || 0).toFixed(2)} ms</span>
                      </div>
                    </button>
                  );
                })
              )}
            </div>
          </section>
        )}

        {/* Center Panel: Decision Explanation, Timeline & Request Trace */}
        <section
          aria-label="Decision explanation and trace"
          className={`${leftOpen && rightOpen ? "lg:col-span-6" : leftOpen || rightOpen ? "lg:col-span-9" : "lg:col-span-12"} rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-4`}
        >
          {!ev ? (
            <EmptyState title="Select an event" detail="Choose an event from the left panel to inspect its decision explanation and request trace." />
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-3">
                <div>
                  <h3 className="text-sm font-semibold font-mono">{ev.canonical_host}</h3>
                  <div className="text-xs text-[var(--text-muted)]">
                    {ev.http_method} · {eventDirection(ev)} · {ev.timestamp}
                  </div>
                </div>
                <StatusBadge status={effectiveDecision(ev)} />
              </div>

              <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 text-xs space-y-1">
                <div className="font-semibold">Decision Explanation</div>
                <div className="text-[var(--text-secondary)]">{ev.safe_resolution || "No resolution text recorded for this event."}</div>
                <div className="text-[11px] text-[var(--text-muted)]">
                  Reason codes: <span className="font-mono">{reasonCodes(ev).join(", ") || "none recorded"}</span>
                  {matchedRuleIds(ev).length > 0 && <> · Rules: <span className="font-mono">{matchedRuleIds(ev).join(", ")}</span></>}
                  {ev.execution_outcome ? <> · Outcome: <span className="font-mono">{String(ev.execution_outcome)}</span></> : null}
                </div>
                <div className="text-[11px] text-[var(--text-muted)]">
                  Categories: {(ev.categories || []).join(", ") || "none"} · Model invoked: {String(Boolean(ev.model_invoked))}
                </div>
              </div>

              <div className="space-y-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">Request Trace Waterfall</h4>
                {spans.length === 0 ? (
                  <EmptyState title="No detailed span trace stored" detail="Fast-path or summary-only event without granular span records." />
                ) : (
                  <div className="space-y-2">
                    {spans.map((sp, i) => (
                      <div key={i} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-2.5 text-xs">
                        <div className="flex items-center justify-between font-mono">
                          <span>{sp.stage}</span>
                          <span className="tabular-nums" style={{ color: "var(--accent)" }}>
                            {Number(sp.duration_ms || 0).toFixed(2)} ms
                          </span>
                        </div>
                        <div className="mt-1 h-1.5 w-full rounded bg-[var(--bg-surface)]">
                          <div
                            className="h-1.5 rounded"
                            style={{
                              width: `${Math.min(100, Math.max(8, Number(sp.duration_ms || 1) * 5))}%`,
                              backgroundColor: "var(--accent)",
                            }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </section>

        {/* Right Panel: Evidence, Trust, Policy & Enforcement Details */}
        {rightOpen && (
          <section aria-label="Evidence and policy details" className="lg:col-span-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-3 text-xs">
            <h3 className="text-sm font-semibold">Evidence & Provenance</h3>
            {!ev ? (
              <div className="text-[var(--text-muted)]">No event selected.</div>
            ) : (
              <div className="space-y-3">
                <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-2.5 space-y-1">
                  <div className="text-[var(--text-muted)]">Decision Basis</div>
                  <div className="font-mono font-semibold">
                    {(ev.evidence_ids || []).length > 0
                      ? "Verified / Retrieved Evidence"
                      : "Policy-Only (Deterministic)"}
                  </div>
                  <div className="text-[11px] text-[var(--text-muted)]">
                    {effectiveDecision(ev) === "DENY"
                      ? "Next step: Blocked before upstream transmission. Review payload/destination or add explicit exception only if authorized."
                      : effectiveDecision(ev) === "WARN"
                      ? "Next step: Held for user/admin confirmation. Inspect evidence IDs before proceeding."
                      : "Next step: Allowed safely; no further action required."}
                  </div>
                </div>
                <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-2.5 space-y-1">
                  <div className="text-[var(--text-muted)]">Knowledge Revision</div>
                  <div className="font-mono font-semibold">{ev.knowledge_revision ?? "Not bound"}</div>
                </div>
                <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-2.5 space-y-1">
                  <div className="text-[var(--text-muted)]">Evidence IDs</div>
                  {(ev.evidence_ids || []).length === 0 ? (
                    <div className="text-[var(--text-muted)]">No external evidence IDs attached.</div>
                  ) : (
                    <div className="flex flex-wrap gap-1">
                      {ev.evidence_ids.map((eid: string) => (
                        <button
                          key={eid}
                          onClick={() => onNavigateGraph?.(eid)}
                          className="rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-1.5 py-0.5 font-mono text-[11px] hover:border-[var(--accent)]"
                        >
                          {eid}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                {onNavigateGraph && (
                  <button
                    onClick={() => onNavigateGraph(ev.canonical_host)}
                    className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 font-medium hover:border-[var(--accent)]"
                  >
                    Explore Host in Knowledge Graph
                  </button>
                )}
              </div>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
