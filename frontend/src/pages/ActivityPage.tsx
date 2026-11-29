import React, { useEffect, useState } from "react";
import { Download, Pause, Play, Radio } from "lucide-react";
import { api } from "../api";
import { DetailDrawer, EmptyState, ErrorBanner, LoadingSkeleton, StatusBadge } from "../components/DesignSystem";
import { effectiveDecision, eventDirection } from "../lib/events";

export default function ActivityPage({ onOpenTrace }: { onOpenTrace: (flowId: string) => void }) {
  const [events, setEvents] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [live, setLive] = useState(true);
  const [decision, setDecision] = useState("");
  const [direction, setDirection] = useState("");
  const [q, setQ] = useState("");
  const [selected, setSelected] = useState<any>(null);

  const load = async () => {
    try {
      setErr("");
      const res = await api.activity({ decision, direction, q, limit: "150" });
      setEvents(res.events || []);
    } catch (e: any) {
      setErr(e?.message || "Failed to load activity");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [decision, direction, q]);

  useEffect(() => {
    if (!live) return;
    const es = new EventSource("/api/activity/stream");
    es.onmessage = (msg) => {
      try {
        const item = JSON.parse(msg.data);
        setEvents((prev) => [item, ...prev.filter((x) => x.event_id !== item.event_id)].slice(0, 200));
      } catch {
        // ignore malformed heartbeat
      }
    };
    return () => es.close();
  }, [live]);

  const exportSanitized = () => {
    const blob = new Blob([JSON.stringify(events, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "mira-activity-sanitized.json";
    a.click();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
        <div className="flex flex-wrap items-center gap-2">
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Filter host, reason code, event ID..."
            aria-label="Filter activity"
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs"
          />
          <select value={decision} onChange={(e) => setDecision(e.target.value)} aria-label="Decision filter" className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5 text-xs">
            <option value="">All Decisions</option>
            <option value="ALLOW">ALLOW</option>
            <option value="WARN">WARN</option>
            <option value="DENY">DENY</option>
          </select>
          <select value={direction} onChange={(e) => setDirection(e.target.value)} aria-label="Direction filter" className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5 text-xs">
            <option value="">All Directions</option>
            <option value="REQUEST">REQUEST</option>
            <option value="RESPONSE">RESPONSE</option>
          </select>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setLive((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${
              live ? "bg-emerald-500/20 text-emerald-400" : "border border-[var(--border-subtle)] text-[var(--text-muted)]"
            }`}
          >
            {live ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
            {live ? "Live Stream (Pause)" : "Paused (Resume)"}
          </button>
          <button onClick={exportSanitized} className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-elevated)]">
            <Download className="h-3.5 w-3.5" /> Export JSON
          </button>
        </div>
      </div>

      {err && <ErrorBanner error={err} onRetry={load} />}
      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : events.length === 0 ? (
        <EmptyState title="No matching events" detail="Adjust filters or send traffic through MIRA proxy to observe live SSE events." />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Dir</th>
                <th className="px-4 py-3">Method & Host</th>
                <th className="px-4 py-3">Decision</th>
                <th className="px-4 py-3">Outcome</th>
                <th className="px-4 py-3">Path</th>
                <th className="px-4 py-3">Reason Codes</th>
                <th className="px-4 py-3 text-right">Latency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {events.map((ev) => {
                const effDec = effectiveDecision(ev);
                const dir = eventDirection(ev);
                return (
                  <tr
                    key={ev.event_id}
                    onClick={() => setSelected(ev)}
                    className="cursor-pointer hover:bg-[var(--bg-elevated)]"
                  >
                    <td className="px-4 py-2.5 font-mono text-[11px] text-[var(--text-muted)]">{ev.timestamp?.slice(11, 23)}</td>
                    <td className="px-4 py-2.5 font-mono">{dir}</td>
                    <td className="px-4 py-2.5 font-medium">{ev.http_method} {ev.canonical_host}</td>
                    <td className="px-4 py-2.5"><StatusBadge status={effDec} /></td>
                    <td className="px-4 py-2.5"><StatusBadge status={ev.execution_outcome} /></td>
                    <td className="px-4 py-2.5">{ev.model_invoked ? "smart" : ev.cache_hit ? "cache" : "fast"}</td>
                    <td className="px-4 py-2.5 font-mono text-[11px]">{(ev.reason_codes || []).join(", ")}</td>
                    <td className="px-4 py-2.5 text-right tabular-nums">{Number(ev.latency_ms || 0).toFixed(2)} ms</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <DetailDrawer open={!!selected} title={selected ? `Event ${selected.event_id}` : ""} onClose={() => setSelected(null)}>
        {selected && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between">
              <StatusBadge status={selected.response_decision || selected.request_decision || "UNKNOWN"} />
              <button
                onClick={() => {
                  const fid = selected.flow_id;
                  setSelected(null);
                  onOpenTrace(fid);
                }}
                className="inline-flex items-center gap-1 rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-500"
              >
                <Radio className="h-3.5 w-3.5" /> Inspect Request Trace
              </button>
            </div>
            <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 space-y-1.5">
              <div><span className="text-[var(--text-muted)]">Flow ID:</span> <span className="font-mono">{selected.flow_id}</span></div>
              <div><span className="text-[var(--text-muted)]">Destination:</span> {selected.canonical_host}</div>
              <div><span className="text-[var(--text-muted)]">Coverage:</span> {selected.inspection_coverage}</div>
              <div><span className="text-[var(--text-muted)]">Model:</span> {selected.model_version} (invoked={String(selected.model_invoked)})</div>
              <div><span className="text-[var(--text-muted)]">Safe Resolution:</span> {selected.safe_resolution}</div>
              <div><span className="text-[var(--text-muted)]">Evidence IDs:</span> {(selected.evidence_ids || []).join(", ") || "None (deterministic rule)"}</div>
            </div>
            <pre className="overflow-x-auto rounded-lg border border-[var(--border-subtle)] bg-black/30 p-3 font-mono text-[11px]">
              {JSON.stringify(selected, null, 2)}
            </pre>
          </div>
        )}
      </DetailDrawer>
    </div>
  );
}
