import React, { useEffect, useState } from "react";
import { ArrowDown, ArrowUp, ChevronDown, ChevronRight, Columns2, Eye, EyeOff, RotateCcw, SlidersHorizontal } from "lucide-react";
import { api, TimeRange } from "../api";
import { EChartBox, EmptyState, ErrorBanner, LoadingSkeleton, MetricCard, StatusBadge } from "../components/DesignSystem";
import { useTheme } from "../theme/ThemeContext";
import { formatDurationMs, formatNumber, t } from "../i18n/translations";
import { loadSavedWidgets, PRESETS, PresetId, saveWidgets, WidgetConfig } from "../workspace/presets";

export default function OverviewPage({
  preset,
  timeRange,
  onNavigate,
}: {
  preset: PresetId;
  timeRange: TimeRange;
  onNavigate: (tab: string, eventId?: string) => void;
}) {
  const { prefs, tokens } = useTheme();
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState<string>("");
  const [customizing, setCustomizing] = useState(false);
  const [widgets, setWidgets] = useState<WidgetConfig[]>(() => loadSavedWidgets(preset));
  const [level3Open, setLevel3Open] = useState<boolean>(PRESETS[preset].showLevel3ByDefault);

  useEffect(() => {
    setWidgets(loadSavedWidgets(preset));
    setLevel3Open(PRESETS[preset].showLevel3ByDefault);
  }, [preset]);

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

  const updateWidgets = (next: WidgetConfig[]) => {
    setWidgets(next);
    saveWidgets(preset, next);
  };

  const moveWidget = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= widgets.length) return;
    const next = [...widgets];
    [next[idx], next[target]] = [next[target], next[idx]];
    updateWidgets(next);
  };

  const toggleVisible = (idx: number) => {
    if (widgets[idx].mandatory) return;
    const next = widgets.map((w, i) => (i === idx ? { ...w, visible: !w.visible } : w));
    updateWidgets(next);
  };

  const toggleSpan = (idx: number) => {
    const next: WidgetConfig[] = widgets.map((w, i) =>
      i === idx ? { ...w, span: w.span === "full" ? "half" : "full" } : w
    );
    updateWidgets(next);
  };

  const restoreDefaults = () => {
    const def = PRESETS[preset].widgets.map((w) => ({ ...w }));
    updateWidgets(def);
  };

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
    xAxis: { type: "category", data: tsEntries.map(([ts]) => ts) },
    yAxis: { type: "value" },
    series: [
      {
        name: "Flows",
        type: "line",
        smooth: true,
        data: tsEntries.map(([, c]) => c),
        itemStyle: { color: tokens.chartSeries[0] },
        areaStyle: { color: tokens.selectionBg },
      },
    ],
  };

  const decisionChart = {
    tooltip: { trigger: "item" },
    series: [
      {
        type: "pie",
        radius: ["52%", "76%"],
        label: { color: tokens.textSecondary, fontSize: 11 },
        data: [
          { name: "Allowed", value: allowedTotal, itemStyle: { color: tokens.statusGood } },
          { name: "Held (Warn)", value: m.warn_count || 0, itemStyle: { color: tokens.statusWarn } },
          { name: "Denied / Withheld", value: blockedTotal, itemStyle: { color: tokens.statusDanger } },
        ],
      },
    ],
  };

  const hostBarChart = {
    tooltip: { trigger: "axis" },
    grid: { left: 110, right: 16, top: 10, bottom: 24 },
    xAxis: { type: "value" },
    yAxis: { type: "category", data: topHosts.map(([h]) => h).reverse() },
    series: [{ type: "bar", data: topHosts.map(([, c]) => c).reverse(), itemStyle: { color: tokens.chartSeries[1] } }],
  };

  const renderWidget = (w: WidgetConfig) => {
    if (w.id === "kpis") {
      return (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricCard label="Observed Flows" value={formatNumber(prefs.locale, m.total_flows || 0)} sub={`DB ${(((m.telemetry_db_bytes ?? m.db_size_bytes) || 0) / 1024).toFixed(1)} KB`} tone="teal" />
          <MetricCard label="Allowed" value={formatNumber(prefs.locale, allowedTotal)} sub={`Forwarded ${m.forwarded_requests} · Delivered ${m.delivered_responses}`} tone="good" />
          <MetricCard label="Held (Warn)" value={formatNumber(prefs.locale, m.warn_count || 0)} sub="Pending verification" tone="warn" />
          <MetricCard label="Enforced (Deny / Withhold)" value={formatNumber(prefs.locale, blockedTotal)} sub={`Blocked ${m.blocked_requests} · Withheld ${m.withheld_responses}`} tone="danger" />
        </div>
      );
    }
    if (w.id === "timeseries") {
      return (
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-sm font-semibold">Network Activity Time Series (flows / min, {timeRange})</h3>
            <span className="text-[11px] text-[var(--text-muted)]">Source: SQLite WAL</span>
          </div>
          {tsEntries.length === 0 ? <EmptyState title="No time-series buckets" detail="Generate traffic through proxy to observe flow cadence." /> : <EChartBox option={timeSeriesChart} height={210} ariaLabel="Network activity time series chart" />}
        </div>
      );
    }
    if (w.id === "decisions") {
      return (
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
          <h3 className="mb-2 text-sm font-semibold">Policy Decision Distribution</h3>
          {m.total_flows === 0 ? <EmptyState title="No flows yet" detail="Send traffic through the MIRA proxy to observe live policy decisions." /> : <EChartBox option={decisionChart} height={220} ariaLabel="Policy decision distribution chart" />}
        </div>
      );
    }
    if (w.id === "destinations") {
      return (
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
          <h3 className="mb-2 text-sm font-semibold">Top Observed Destinations</h3>
          {topHosts.length === 0 ? <EmptyState title="No host data" detail="No canonical hosts recorded in window." /> : <EChartBox option={hostBarChart} height={220} ariaLabel="Top observed destinations chart" />}
        </div>
      );
    }
    if (w.id === "governance") {
      return (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <MetricCard label="Registered Agents" value={data.agents.length} sub="Signed delegation scope" tone="teal" />
          <MetricCard label="Security Inbox Cases" value={data.inbox.length} sub="Review & evidence queue" tone={data.inbox.length > 0 ? "warn" : "good"} />
          <MetricCard label="Knowledge & E5" value={`${data.kh.active_evidence_count} records`} sub={`Embedded: ${data.kh.embedded_evidence_count} (${data.kh.embedding_backend || "none"})`} />
        </div>
      );
    }
    if (w.id === "diagnostics") {
      return (
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-3">
          <button
            onClick={() => setLevel3Open((v) => !v)}
            aria-expanded={level3Open}
            className="flex w-full items-center justify-between text-left text-sm font-semibold"
          >
            <span>{t(prefs.locale, "overview.level3")}</span>
            {level3Open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          </button>
          {level3Open && (
            <div className="space-y-4 pt-2">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <MetricCard label="Fast Path / Cache" value={fastCount} sub={`Cache hits: ${m.decision_cache_hits || 0}`} />
                <MetricCard label="Smart Path (Qwen)" value={smartCount} sub={`Model calls: ${m.model_invocations || 0}`} />
                <MetricCard label="Latency p50 / p95" value={formatDurationMs(prefs.locale, m.p50_latency_ms || 0)} sub={`p95: ${formatDurationMs(prefs.locale, m.p95_latency_ms || 0)}`} />
                <MetricCard label="Knowledge & E5" value={`${data.kh.active_evidence_count} records`} sub={`Embedded: ${data.kh.embedded_evidence_count} (${data.kh.embedding_backend || "none"})`} />
              </div>
              <div className="flex flex-wrap gap-2">
                {Object.keys(catCounts).length === 0 ? (
                  <span className="text-xs text-[var(--text-muted)]">No blocked/held event categories in current window.</span>
                ) : (
                  Object.entries(catCounts).map(([cat, cnt]) => (
                    <span key={cat} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1 text-xs font-mono">
                      {cat}: <strong style={{ color: "var(--accent)" }}>{cnt}</strong>
                    </span>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      );
    }
    return null;
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--section-gap)" }}>
      {/* Level 1: Mandatory Protection Coverage & Recommended Actions */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={data.kh.e5_status === "ready" ? "READY" : "DEGRADED"} />
              <span className="text-xs text-[var(--text-muted)]">Window: {timeRange} · KB rev {data.kh.knowledge_revision}</span>
            </div>
            <h2 className="text-lg font-semibold text-[var(--text-primary)]">
              {preset === "personal"
                ? `Protection Active — ${formatNumber(prefs.locale, blockedTotal)} policy actions enforced`
                : `Pipeline Telemetry — Fast Path (${fastCount}) vs Smart Path (${smartCount}) · p50 ${formatDurationMs(prefs.locale, m.p50_latency_ms || 0)}`}
            </h2>
            <p className="text-xs text-[var(--text-muted)]">{t(prefs.locale, "overview.boundary")}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => onNavigate("investigation")}
              className="rounded-lg px-3 py-1.5 text-xs font-medium"
              style={{ backgroundColor: "var(--accent)", color: "var(--accent-contrast)" }}
            >
              Open Investigation
            </button>
            <button
              onClick={() => onNavigate("activity")}
              className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs font-medium hover:border-[var(--accent)]"
            >
              Inspect Live Activity
            </button>
            <button
              onClick={() => onNavigate("lab")}
              className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs font-medium hover:border-[var(--accent)]"
            >
              Security Inbox ({data.inbox.length})
            </button>
            <button
              onClick={() => setCustomizing((v) => !v)}
              aria-expanded={customizing}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs font-medium hover:border-[var(--accent)]"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
              {t(prefs.locale, "overview.customize")}
            </button>
          </div>
        </div>

        {customizing && (
          <div className="mt-4 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold">Workspace Layout Controls (Keyboard Accessible)</span>
              <button onClick={restoreDefaults} className="inline-flex items-center gap-1 text-xs font-medium hover:underline" style={{ color: "var(--accent)" }}>
                <RotateCcw className="h-3 w-3" aria-hidden="true" /> {t(prefs.locale, "overview.restore")}
              </button>
            </div>
            <div className="grid grid-cols-1 gap-1.5 md:grid-cols-2">
              {widgets.map((w, idx) => (
                <div key={w.id} className="flex items-center justify-between rounded border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1.5 text-xs">
                  <span>{w.label}{w.mandatory ? " (Required)" : ""}</span>
                  <div className="flex items-center gap-1">
                    <button onClick={() => moveWidget(idx, -1)} disabled={idx === 0} aria-label={`Move ${w.label} up`} className="rounded p-1 hover:bg-[var(--bg-elevated)] disabled:opacity-40">
                      <ArrowUp className="h-3.5 w-3.5" />
                    </button>
                    <button onClick={() => moveWidget(idx, 1)} disabled={idx === widgets.length - 1} aria-label={`Move ${w.label} down`} className="rounded p-1 hover:bg-[var(--bg-elevated)] disabled:opacity-40">
                      <ArrowDown className="h-3.5 w-3.5" />
                    </button>
                    <button onClick={() => toggleSpan(idx)} aria-label={`Resize ${w.label}`} className="rounded p-1 hover:bg-[var(--bg-elevated)]" title={`Width: ${w.span}`}>
                      <Columns2 className="h-3.5 w-3.5" />
                    </button>
                    <button onClick={() => toggleVisible(idx)} disabled={w.mandatory} aria-label={`${w.visible ? "Hide" : "Show"} ${w.label}`} className="rounded p-1 hover:bg-[var(--bg-elevated)] disabled:opacity-40">
                      {w.visible ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Level 2 & 3 Customizable Widget Grid */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {widgets
          .filter((w) => w.visible)
          .map((w) => (
            <div key={w.id} className={w.span === "full" ? "lg:col-span-2" : "lg:col-span-1"}>
              {renderWidget(w)}
            </div>
          ))}
      </div>
    </div>
  );
}
