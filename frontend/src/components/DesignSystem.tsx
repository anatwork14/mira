import React, { useEffect, useMemo, useRef } from "react";
import * as echarts from "echarts";
import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert, X } from "lucide-react";
import { useTheme } from "../theme/ThemeContext";

export function MetricCard({
  label,
  value,
  sub,
  tone = "neutral",
}: {
  label: string;
  value: string | number;
  sub?: string;
  tone?: "neutral" | "good" | "warn" | "danger" | "teal";
}) {
  const borderColor =
    tone === "good"
      ? "var(--status-good)"
      : tone === "warn"
      ? "var(--status-warn)"
      : tone === "danger"
      ? "var(--status-danger)"
      : tone === "teal"
      ? "var(--accent)"
      : "var(--border-subtle)";
  return (
    <div
      className="rounded-xl border bg-[var(--bg-surface)] shadow-sm"
      style={{ padding: "var(--card-pad)", borderColor }}
    >
      <div className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">{label}</div>
      <div className="mt-1.5 text-2xl font-semibold tabular-nums text-[var(--text-primary)]">{value}</div>
      {sub && <div className="mt-1 text-xs text-[var(--text-muted)]">{sub}</div>}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const s = (status || "UNKNOWN").toUpperCase();
  if (["ALLOW", "OK", "READY", "FORWARDED", "DELIVERED_TO_CLIENT", "EXECUTED", "HIGHER_OBSERVED_TRUST", "ACTIVE", "ACCEPTED"].includes(s)) {
    return (
      <span
        className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium"
        style={{ backgroundColor: "var(--status-good-bg)", color: "var(--status-good)" }}
      >
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        {s}
      </span>
    );
  }
  if (["WARN", "HELD_WARN", "REVIEW", "PARTIAL", "PARTIAL_INDEX", "SKIPPED", "DEGRADED"].includes(s)) {
    return (
      <span
        className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium"
        style={{ backgroundColor: "var(--status-warn-bg)", color: "var(--status-warn)" }}
      >
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        {s}
      </span>
    );
  }
  if (["DENY", "BLOCKED_BEFORE_UPSTREAM", "WITHHELD_FROM_CLIENT", "FAILED", "ERROR", "HIGH_CONCERN", "OVERRIDDEN_MALICIOUS", "REVOKED"].includes(s)) {
    return (
      <span
        className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium"
        style={{ backgroundColor: "var(--status-danger-bg)", color: "var(--status-danger)" }}
      >
        <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
        {s}
      </span>
    );
  }
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium"
      style={{ backgroundColor: "var(--status-neutral-bg)", color: "var(--status-neutral)" }}
    >
      <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
      {s}
    </span>
  );
}

export function EmptyState({ title, detail }: { title: string; detail: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[var(--border-subtle)] bg-[var(--bg-surface)] p-8 text-center">
      <HelpCircle className="h-8 w-8 text-[var(--text-muted)]" aria-hidden="true" />
      <div className="mt-2 text-sm font-medium text-[var(--text-primary)]">{title}</div>
      <div className="mt-1 max-w-md text-xs text-[var(--text-muted)]">{detail}</div>
    </div>
  );
}

export function ErrorBanner({ error, onRetry }: { error: string; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex items-center justify-between rounded-xl border px-4 py-3 text-sm"
      style={{ borderColor: "var(--status-danger)", backgroundColor: "var(--status-danger-bg)", color: "var(--status-danger)" }}
    >
      <span>{error}</span>
      {onRetry && (
        <button
          onClick={onRetry}
          className="rounded-md border px-2.5 py-1 text-xs font-medium hover:opacity-90"
          style={{ borderColor: "var(--status-danger)" }}
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function LoadingSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-3" aria-busy="true">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-10 animate-pulse rounded-lg bg-[var(--bg-elevated)]" />
      ))}
    </div>
  );
}

export function DetailDrawer({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/50 backdrop-blur-xs" role="dialog" aria-modal="true" aria-label={title}>
      <div className="flex h-full w-full max-w-xl flex-col border-l border-[var(--border-subtle)] bg-[var(--bg-surface)] shadow-2xl">
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-5 py-4">
          <h3 className="text-base font-semibold text-[var(--text-primary)]">{title}</h3>
          <button onClick={onClose} aria-label="Close drawer" className="rounded-lg p-1.5 hover:bg-[var(--bg-elevated)]">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}

export function EChartBox({
  option,
  height = 240,
  ariaLabel = "Telemetry chart",
}: {
  option: any;
  height?: number;
  ariaLabel?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);
  const { prefs, tokens } = useTheme();

  const themedOption = useMemo(() => {
    const applyAxis = (ax: any) =>
      ax
        ? {
            ...ax,
            axisLabel: { color: tokens.chartAxis, fontSize: 10, ...(ax.axisLabel || {}) },
            axisLine: { lineStyle: { color: tokens.borderSubtle }, ...(ax.axisLine || {}) },
            splitLine: { lineStyle: { color: tokens.chartGrid }, ...(ax.splitLine || {}) },
          }
        : undefined;

    return {
      backgroundColor: "transparent",
      color: tokens.chartSeries,
      aria: {
        enabled: true,
        label: { description: ariaLabel },
        decal: { show: prefs.chartPatterns },
      },
      tooltip: {
        backgroundColor: tokens.tooltipBg,
        borderColor: tokens.borderStrong,
        textStyle: { color: tokens.tooltipText, fontSize: 12 },
        ...(option?.tooltip || {}),
      },
      legend: option?.legend
        ? { textStyle: { color: tokens.textSecondary, fontSize: 11 }, ...option.legend }
        : undefined,
      ...option,
      xAxis: Array.isArray(option?.xAxis) ? option.xAxis.map(applyAxis) : applyAxis(option?.xAxis),
      yAxis: Array.isArray(option?.yAxis) ? option.yAxis.map(applyAxis) : applyAxis(option?.yAxis),
    };
  }, [option, tokens, prefs.chartPatterns, ariaLabel]);

  useEffect(() => {
    if (!ref.current) return;
    if (!chartRef.current) {
      chartRef.current = echarts.init(ref.current);
    }
    chartRef.current.setOption(themedOption, true);
    const onResize = () => chartRef.current?.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
    };
  }, [themedOption]);

  useEffect(() => {
    return () => {
      chartRef.current?.dispose();
      chartRef.current = null;
    };
  }, []);

  return <div ref={ref} role="img" aria-label={ariaLabel} style={{ width: "100%", height }} />;
}
