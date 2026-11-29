import React, { useEffect, useState } from "react";
import { api } from "../api";
import { EmptyState, ErrorBanner, LoadingSkeleton, StatusBadge } from "../components/DesignSystem";

export default function TemporalTracePage({ initialTraceId }: { initialTraceId?: string }) {
  const [traces, setTraces] = useState<any[]>([]);
  const [selectedTrace, setSelectedTrace] = useState<any>(null);
  const [temporal, setTemporal] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const load = async () => {
    try {
      setErr("");
      const [tList, temp] = await Promise.all([api.traces(40), api.temporalGraph(50)]);
      setTraces(tList.traces || []);
      setTemporal(temp);
      if (initialTraceId) {
        try {
          const exact = await api.traceDetail(initialTraceId);
          setSelectedTrace(exact);
          return;
        } catch {
          // fallback to first trace
        }
      }
      if ((tList.traces || []).length > 0) setSelectedTrace(tList.traces[0]);
    } catch (e: any) {
      setErr(e?.message || "Failed to load traces & temporal graph");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [initialTraceId]);

  if (err) return <ErrorBanner error={err} onRetry={load} />;
  if (loading) return <LoadingSkeleton rows={6} />;

  const maxSpan = Math.max(1, ...(selectedTrace?.spans || []).map((s: any) => s.duration_ms || 0));

  return (
    <div className="space-y-6">
      {/* Request Trace Waterfall Inspector */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
        <h3 className="text-sm font-semibold">End-to-End Request Trace Waterfall (UI09)</h3>
        <p className="text-xs text-[var(--text-muted)]">Actual monotonic stage timings recorded per flow direction. Zero raw payloads or private reasoning stored.</p>
        {traces.length === 0 ? (
          <div className="mt-3"><EmptyState title="No request traces recorded yet" detail="Send requests through MIRA proxy to capture monotonic stage waterfalls." /></div>
        ) : (
          <div className="mt-4 grid gap-4 lg:grid-cols-3">
            <div className="max-h-80 space-y-1.5 overflow-y-auto pr-1">
              {traces.map((t) => (
                <button
                  key={t.trace_id}
                  onClick={() => setSelectedTrace(t)}
                  className={`w-full rounded-lg border px-3 py-2 text-left text-xs ${
                    selectedTrace?.trace_id === t.trace_id
                      ? "border-teal-500 bg-teal-500/10"
                      : "border-[var(--border-subtle)] bg-[var(--bg-elevated)] hover:border-teal-500/40"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-medium">{t.direction} {t.canonical_host}</span>
                    <StatusBadge status={t.decision} />
                  </div>
                  <div className="mt-1 flex justify-between text-[11px] text-[var(--text-muted)]">
                    <span>path={t.path_taken}</span>
                    <span>{t.total_ms.toFixed(2)} ms</span>
                  </div>
                </button>
              ))}
            </div>
            <div className="lg:col-span-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-4 text-xs space-y-3">
              {selectedTrace && (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="font-mono font-semibold">{selectedTrace.trace_id}</div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={selectedTrace.decision} />
                      <span className="font-mono text-[var(--text-muted)]">Total: {selectedTrace.total_ms.toFixed(2)} ms</span>
                    </div>
                  </div>
                  <div className="space-y-2">
                    {(selectedTrace.spans || []).map((sp: any, idx: number) => (
                      <div key={idx} className="space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-mono">{sp.stage}</span>
                          <div className="flex items-center gap-2">
                            <StatusBadge status={sp.status} />
                            <span className="w-16 text-right tabular-nums">{Number(sp.duration_ms).toFixed(3)} ms</span>
                          </div>
                        </div>
                        <div className="h-2 w-full rounded-full bg-black/30">
                          <div
                            className="h-2 rounded-full bg-teal-500"
                            style={{ width: `${Math.min(100, Math.max(2, (sp.duration_ms / maxSpan) * 100))}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="grid grid-cols-2 gap-2 border-t border-[var(--border-subtle)] pt-2 text-[11px] text-[var(--text-muted)]">
                    <div>Policy: {selectedTrace.policy_version}</div>
                    <div>Model: {selectedTrace.model_version}</div>
                    <div>KB Rev: {selectedTrace.knowledge_version}</div>
                    <div>Evidence: {(selectedTrace.evidence_ids || []).join(", ") || "None"}</div>
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Temporal Observation Graph */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold">Temporal Observation Graph (UI08)</h3>
            <p className="text-xs text-[var(--text-muted)]">
              Bounded 300s sliding window. Explicitly separates <span className="font-mono">observed_event</span> from <span className="font-mono">temporal_correlation</span> (never presented as confirmed causal attack chains).
            </p>
          </div>
          <span className="text-xs text-[var(--text-muted)]">
            Events: {temporal?.stats?.events ?? 0} · Edges: {temporal?.stats?.edges ?? 0}
          </span>
        </div>
        {!temporal || temporal.nodes?.length === 0 ? (
          <div className="mt-3"><EmptyState title="No active temporal observations" detail="Session-scoped observations appear here during active traffic windows and expire automatically." /></div>
        ) : (
          <div className="mt-3 grid gap-3 md:grid-cols-2 text-xs">
            <div className="space-y-2">
              <div className="font-semibold text-[var(--text-muted)]">Observed Events (observed_event)</div>
              {temporal.nodes.slice(0, 12).map((n: any) => (
                <div key={n.id} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-2.5">
                  <div className="flex justify-between">
                    <span className="font-mono">{n.canonical_host} ({n.direction || n.node_type})</span>
                    <StatusBadge status={n.decision || "UNKNOWN"} />
                  </div>
                  <div className="mt-1 text-[11px] text-[var(--text-muted)]">
                    Session: {n.session_id} · Reasons: {(n.reason_codes || []).join(", ") || "none"}
                  </div>
                </div>
              ))}
            </div>
            <div className="space-y-2">
              <div className="font-semibold text-[var(--text-muted)]">Temporal Correlations (temporal_correlation)</div>
              {temporal.edges.slice(0, 12).map((e: any, idx: number) => (
                <div key={idx} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-2.5 font-mono text-[11px]">
                  {e.source} —[<span className="text-teal-400">{e.relation}</span>]→ {e.target}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
