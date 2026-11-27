import React, { useEffect, useRef } from "react";
import * as echarts from "echarts";
import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert, X } from "lucide-react";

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
  const ring =
    tone === "good"
      ? "border-emerald-500/30"
      : tone === "warn"
      ? "border-amber-500/30"
      : tone === "danger"
      ? "border-rose-500/30"
      : tone === "teal"
      ? "border-teal-500/40"
      : "border-[var(--border-subtle)]";
  return (
    <div className={`rounded-xl border ${ring} bg-[var(--bg-card)] p-4 shadow-sm`}>
      <div className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">{label}</div>
      <div className="mt-1.5 text-2xl font-semibold tabular-nums">{value}</div>
      {sub && <div className="mt-1 text-xs text-[var(--text-muted)]">{sub}</div>}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const s = (status || "UNKNOWN").toUpperCase();
  if (["ALLOW", "OK", "READY", "FORWARDED", "DELIVERED_TO_CLIENT", "EXECUTED", "HIGHER_OBSERVED_TRUST", "ACTIVE", "ACCEPTED"].includes(s)) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-medium text-emerald-400">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        {s}
      </span>
    );
  }
  if (["WARN", "HELD_WARN", "REVIEW", "PARTIAL", "PARTIAL_INDEX", "SKIPPED", "DEGRADED"].includes(s)) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-xs font-medium text-amber-400">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
        {s}
      </span>
    );
  }
  if (["DENY", "BLOCKED_BEFORE_UPSTREAM", "WITHHELD_FROM_CLIENT", "FAILED", "ERROR", "HIGH_CONCERN", "OVERRIDDEN_MALICIOUS", "REVOKED"].includes(s)) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/15 px-2.5 py-0.5 text-xs font-medium text-rose-400">
        <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
        {s}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-slate-500/15 px-2.5 py-0.5 text-xs font-medium text-slate-400">
      <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
      {s}
    </span>
  );
}

export function EmptyState({ title, detail }: { title: string; detail: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[var(--border-subtle)] bg-[var(--bg-card)] p-8 text-center">
      <HelpCircle className="h-8 w-8 text-[var(--text-muted)]" />
      <div className="mt-2 text-sm font-medium">{title}</div>
      <div className="mt-1 max-w-md text-xs text-[var(--text-muted)]">{detail}</div>
    </div>
  );
}

export function ErrorBanner({ error, onRetry }: { error: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-center justify-between rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
      <span>{error}</span>
      {onRetry && (
        <button onClick={onRetry} className="rounded-md border border-rose-400/40 px-2.5 py-1 text-xs font-medium hover:bg-rose-500/20">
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
      <div className="flex h-full w-full max-w-xl flex-col border-l border-[var(--border-subtle)] bg-[var(--bg-card)] shadow-2xl">
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] px-5 py-4">
          <h3 className="text-base font-semibold">{title}</h3>
          <button onClick={onClose} aria-label="Close drawer" className="rounded-lg p-1.5 hover:bg-[var(--bg-elevated)]">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}

export function EChartBox({ option, height = 240 }: { option: any; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const chart = echarts.init(ref.current);
    chart.setOption(option);
    const onResize = () => chart.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.dispose();
    };
  }, [option]);
  return <div ref={ref} style={{ height }} className="w-full" />;
}
