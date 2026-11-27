import React, { useEffect, useState } from "react";
import { api, ExperienceMode, TimeRange } from "../api";
import { EChartBox, EmptyState, ErrorBanner, LoadingSkeleton, MetricCard, StatusBadge } from "../components/DesignSystem";

export default function OverviewPage({
  mode,
  timeRange,
  onNavigate,
}: {
  mode: ExperienceMode;
  timeRange: TimeRange;
  onNavigate: (tab: string) => void;
}) {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState<string>("");

  const load = async () => {
    try {
      setErr("");
      const [ov, act, kh, inbox, agents] = await Promise.all([
        api.overview(),
        api.activity({ limit: "200" }),
        api.knowledgeHealth(),
        api.inbox(),
        api.agents(),
      ]);
      setData({ ov, events: act.events || [], kh, inbox: inbox.cases || [], agents: agents.agents || [] });
    } catch (e: any) {
      setErr(e?.message || "Failed to load overview");
    }
  };

  useEffect(() => {
    load();
  }, [timeRange]);

  if (err) return <ErrorBanner error={err} onRetry={load} />;
  if (!data) return <LoadingSkeleton rows={6} />;

  const m = data.ov.metrics;
  const events: any[] = data.events;
  const blockedTotal = (m.blocked_requests || 0) + (m.withheld_responses || 0);
  const allowedTotal = (m.forwarded_requests || 0) + (m.delivered_responses || 0);
  const fastCount = events.filter((e) => !e.model_invoked).length;
  const smartCount = events.filter((e) => e.model_invoked).length;

  const hostCounts: Record<string, number> = {};
  const catCounts: Record<string, number> = {};
  events.forEach((e) => {
    hostCounts[e.canonical_host] = (hostCounts[e.canonical_host] || 0) + 1;
    (e.categories || []).forEach((c: string) => {
      catCounts[c] = (catCounts[c] || 0) + 1;
    });
  });
  const topHosts = Object.entries(hostCounts).sort((a, b) => b[1] - a[1]).slice(0, 6);

  const buckets: Record<string, number> = {};
  events.forEach((e) => {
    const key = (e.timestamp || "").slice(11, 16);
    if (key) buckets[key] = (buckets[key] || 0) + 1;
  });
  const tsEntries = Object.entries(buckets).sort((a, b) => a[0].localeCompare(b[0])).slice(-20);
  const timeSeriesChart = {
    tooltip: { trigger: "axis" },
    grid: { left: 40, right: 16, top: 14, bottom: 26 },
    xAxis: { type: "category", data: tsEntries.map(([t]) => t), axisLabel: { color: "#94a3b8", fontSize: 10 } },
    yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10 } },
    series: [{ name: "Flows", type: "line", smooth: true, data: tsEntries.map(([, c]) => c), itemStyle: { color: "#14b8a6" }, areaStyle: { color: "rgba(20,184,166,0.15)" } }],
  };

  const decisionChart = {
    tooltip: { trigger: "item" },
    series: [
      {
        type: "pie",
        radius: ["52%", "76%"],
        label: { color: "#94a3b8", fontSize: 11 },
        data: [
          { name: "Allowed", value: allowedTotal, itemStyle: { color: "#10b981" } },
          { name: "Held (Warn)", value: m.warn_count || 0, itemStyle: { color: "#f59e0b" } },
          { name: "Denied / Withheld", value: blockedTotal, itemStyle: { color: "#f43f5e" } },
        ],
      },
    ],
  };

  const hostsChart = {
    tooltip: { trigger: "axis" },
    grid: { left: 120, right: 20, top: 10, bottom: 25 },
    xAxis: { type: "value", axisLabel: { color: "#94a3b8" } },
    yAxis: {
      type: "category",
      data: topHosts.map(([h]) => h).reverse(),
      axisLabel: { color: "#94a3b8", fontSize: 11 },
    },
    series: [
      {
        type: "bar",
        data: topHosts.map(([, c]) => c).reverse(),
        itemStyle: { color: "#14b8a6", borderRadius: [0, 4, 4, 0] },
      },
    ],
  };

  return (
    <div className="space-y-6">
      {/* Experience-tailored hero */}
      <div className="rounded-xl border border-teal-500/30 bg-[var(--bg-card)] p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <StatusBadge status={data.kh.e5_status === "ready" ? "READY" : "DEGRADED"} />
              <span className="text-xs text-[var(--text-muted)]">Window: {timeRange} · KB rev {data.kh.knowledge_revision ?? 0}</span>
            </div>
            <h2 className="mt-2 text-lg font-semibold">
              {mode === "personal"
                ? blockedTotal > 0
                  ? `Protection Active — ${blockedTotal} risky or unauthorized actions stopped`
                  : "Protection Active — Explicit HTTP/HTTPS proxy & local AI ready"
                : mode === "developer"
                ? `Pipeline Telemetry — Fast Path (${fastCount}) vs Smart Path (${smartCount}) · p50 ${m.p50_latency_ms.toFixed(2)} ms`
                : `Organization Control Plane — ${data.inbox.length} Inbox Cases · ${data.agents.length} Registered Agents`}
            </h2>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              {mode === "personal"
                ? "MIRA inspects explicit HTTP/HTTPS traffic locally. Denied flows do not automatically imply confirmed malware; review blocked items in Activity or Inbox."
                : mode === "developer"
                ? "All metrics below reflect actual SQLite WAL TelemetryStore & KnowledgeStore records. No synthetic filler metrics."
                : "Navigation mode does not alter server-side RBAC. Mutations require valid admin authorization."}
            </p>
          </div>
          <div className="flex gap-2">
            <button onClick={() => onNavigate("activity")} className="rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-500">
              Inspect Live Activity
            </button>
            <button onClick={() => onNavigate("inbox")} className="rounded-lg border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-elevated)]">
              Open Security Inbox ({data.inbox.length})
            </button>
          </div>
        </div>
      </div>

      {/* Real KPI Cards */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <MetricCard label="Observed Flows" value={m.observed_flows} sub={`DB ${(m.db_size_bytes / 1024).toFixed(1)} KB`} tone="teal" />
        <MetricCard label="Allowed" value={allowedTotal} sub={`Forwarded ${m.forwarded_requests} · Delivered ${m.delivered_responses}`} tone="good" />
        <MetricCard label="Held (WARN)" value={m.warn_count} sub="Pending verification" tone="warn" />
        <MetricCard label="Denied / Withheld" value={blockedTotal} sub={`Blocked ${m.blocked_requests} · Withheld ${m.withheld_responses}`} tone="danger" />
        <MetricCard label="Fast Path / Cache" value={fastCount} sub={`Cache hits: ${m.cache_hits}`} />
        <MetricCard label="Smart Path (Qwen)" value={smartCount} sub={`Model calls: ${m.model_invocations}`} />
        <MetricCard label="Latency p50 / p95" value={`${m.p50_latency_ms.toFixed(2)} ms`} sub={`p95: ${m.p95_latency_ms.toFixed(2)} ms`} />
        <MetricCard
          label="Knowledge & E5"
          value={`${data.kh.active_evidence_count ?? 0} records`}
          sub={`Embedded: ${data.kh.embedded_evidence_count ?? 0} (${data.kh.embedding_backend || "unavailable"})`}
        />
      </div>

      {/* Charts */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
        <h3 className="mb-2 text-sm font-semibold">Network Activity Time Series (flows / min, {timeRange})</h3>
        {tsEntries.length > 0 ? (
          <EChartBox option={timeSeriesChart} height={190} />
        ) : (
          <EmptyState title="No time-series buckets yet" detail="Observed proxy flows will plot chronologically here." />
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
          <h3 className="mb-2 text-sm font-semibold">Decision Distribution</h3>
          {m.observed_flows > 0 ? (
            <EChartBox option={decisionChart} height={220} />
          ) : (
            <EmptyState title="No observed flows yet" detail="Send traffic through the MIRA proxy to populate real decision distributions." />
          )}
        </div>
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
          <h3 className="mb-2 text-sm font-semibold">Top Observed Destinations</h3>
          {topHosts.length > 0 ? (
            <EChartBox option={hostsChart} height={220} />
          ) : (
            <EmptyState title="No destinations recorded" detail="Observed destination hosts will appear here once requests flow through MIRA." />
          )}
        </div>
      </div>

      {/* Categories & Health */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
        <h3 className="mb-3 text-sm font-semibold">Security Event Categories</h3>
        {Object.keys(catCounts).length === 0 ? (
          <div className="text-xs text-[var(--text-muted)]">No risk categories triggered in current window.</div>
        ) : (
          <div className="flex flex-wrap gap-2">
            {Object.entries(catCounts).map(([cat, cnt]) => (
              <span key={cat} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1 text-xs font-medium">
                {cat}: <span className="text-teal-400">{cnt}</span>
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
