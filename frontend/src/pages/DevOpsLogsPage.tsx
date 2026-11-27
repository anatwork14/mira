import React, { useEffect, useState } from "react";
import { Copy, Pause, Play } from "lucide-react";
import { api } from "../api";
import { EmptyState, ErrorBanner, LoadingSkeleton, MetricCard, StatusBadge } from "../components/DesignSystem";

export default function DevOpsLogsPage() {
  const [logs, setLogs] = useState<any[]>([]);
  const [runtime, setRuntime] = useState<any>(null);
  const [models, setModels] = useState<any>(null);
  const [retrieval, setRetrieval] = useState<any>(null);
  const [service, setService] = useState("");
  const [level, setLevel] = useState("");
  const [q, setQ] = useState("");
  const [live, setLive] = useState(true);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    try {
      setErr("");
      const [lRes, rRes, mRes, retRes] = await Promise.all([
        api.logs({ service, level, q, limit: "120" }),
        api.runtimeMetrics(),
        api.modelMetrics(),
        api.retrievalMetrics(),
      ]);
      setLogs(lRes.logs || []);
      setRuntime(rRes);
      setModels(mRes);
      setRetrieval(retRes);
    } catch (e: any) {
      setErr(e?.message || "Failed to load logs & runtime metrics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [service, level, q]);

  useEffect(() => {
    if (!live) return;
    const es = new EventSource("/api/logs/stream");
    es.onmessage = (msg) => {
      try {
        const item = JSON.parse(msg.data);
        setLogs((prev) => [item, ...prev.filter((x) => x.log_id !== item.log_id)].slice(0, 200));
      } catch {
        // ignore
      }
    };
    return () => es.close();
  }, [live]);

  if (err) return <ErrorBanner error={err} onRetry={load} />;
  if (loading) return <LoadingSkeleton rows={6} />;

  return (
    <div className="space-y-6">
      {/* AI & Runtime Observability (UI11) */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <MetricCard label="Qwen Model" value={models?.qwen?.model_variant || "none"} sub={`Invocations: ${models?.qwen?.invocations ?? 0}`} tone="teal" />
        <MetricCard label="E5 Embedding" value={models?.e5?.status || "unavailable"} sub={`${models?.e5?.backend || "none"} · ${models?.e5?.indexed_evidence_count ?? 0}/${models?.e5?.total_evidence_count ?? 0} indexed`} />
        <MetricCard label="Fast Path p50" value={`${Number(runtime?.fast_path_p50_ms || 0).toFixed(2)} ms`} sub={`Count: ${runtime?.fast_path_count ?? 0}`} tone="good" />
        <MetricCard label="Smart Path p50" value={`${Number(runtime?.smart_path_p50_ms || 0).toFixed(2)} ms`} sub={`Count: ${runtime?.smart_path_count ?? 0}`} />
      </div>

      {/* Structured Log Explorer (UI10) */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold">Structured Log Explorer (Allowlisted Fields Only)</h3>
            <p className="text-xs text-[var(--text-muted)]">KB rev {retrieval?.knowledge_revision ?? 0} · WAL {((runtime?.telemetry?.wal_size_bytes || 0) / 1024).toFixed(1)} KB</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search logs / correlation ID..." aria-label="Search logs" className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs" />
            <select value={service} onChange={(e) => setService(e.target.value)} aria-label="Service filter" className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5 text-xs">
              <option value="">All Services</option>
              <option value="router">router</option>
              <option value="proxy">proxy</option>
              <option value="policy">policy</option>
            </select>
            <select value={level} onChange={(e) => setLevel(e.target.value)} aria-label="Severity filter" className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5 text-xs">
              <option value="">All Levels</option>
              <option value="INFO">INFO</option>
              <option value="WARN">WARN</option>
              <option value="ERROR">ERROR</option>
            </select>
            <button onClick={() => setLive((v) => !v)} className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] px-2.5 py-1.5 text-xs">
              {live ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />} {live ? "Live" : "Paused"}
            </button>
            <button onClick={() => navigator.clipboard?.writeText(JSON.stringify(logs, null, 2))} className="inline-flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] px-2.5 py-1.5 text-xs hover:bg-[var(--bg-elevated)]">
              <Copy className="h-3.5 w-3.5" /> Copy JSON
            </button>
          </div>
        </div>

        {logs.length === 0 ? (
          <EmptyState title="No structured logs recorded" detail="Logs appear as flows route through MIRA." />
        ) : (
          <div className="max-h-96 space-y-1.5 overflow-y-auto font-mono text-[11px]">
            {logs.map((l) => (
              <div key={l.log_id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2">
                <div className="flex items-center gap-2">
                  <span className="text-[var(--text-muted)]">{l.timestamp?.slice(11, 23)}</span>
                  <StatusBadge status={l.level} />
                  <span className="text-teal-400">[{l.service}]</span>
                  <span>{l.message}</span>
                </div>
                <span className="text-[var(--text-muted)]">corr={l.correlation_id.slice(0, 12)}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
