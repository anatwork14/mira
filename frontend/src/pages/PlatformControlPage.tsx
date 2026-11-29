import React, { useEffect, useState } from "react";
import { Cpu, Globe, Shield, ShieldCheck, Terminal } from "lucide-react";
import { api } from "../api";
import { ErrorBanner, LoadingSkeleton, MetricCard, StatusBadge } from "../components/DesignSystem";
import { effectiveDecision } from "../lib/events";

type SurfaceFilter = "all" | "browser" | "proxy" | "mcp";

export default function PlatformControlPage() {
  const [kh, setKh] = useState<any>(null);
  const [models, setModels] = useState<any>(null);
  const [agents, setAgents] = useState<any>(null);
  const [events, setEvents] = useState<any[]>([]);
  const [supervisor, setSupervisor] = useState<any>(null);
  const [passports, setPassports] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [surface, setSurface] = useState<SurfaceFilter>("all");
  const [err, setErr] = useState("");
  const [consentBg, setConsentBg] = useState(true);

  const load = async () => {
    try {
      setErr("");
      const [k, m, a, act, sup, tp, appr] = await Promise.all([
        api.knowledgeHealth(),
        api.modelMetrics(),
        api.agents(),
        api.activity({ limit: "30" }),
        api.runtimeSupervisor().catch(() => null),
        api.toolPassports().catch(() => ({ passports: [] })),
        api.governanceApprovals().catch(() => ({ approvals: [] })),
      ]);
      setKh(k);
      setModels(m);
      setAgents(a);
      setEvents(act.events || []);
      setSupervisor(sup);
      setPassports(tp?.passports || []);
      setApprovals(appr?.approvals || []);
    } catch (e: any) {
      setErr(e?.message || "Failed to load platform control state");
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (err) return <ErrorBanner error={err} onRetry={load} />;
  if (!kh) return <LoadingSkeleton rows={5} />;

  const isTauri = typeof window !== "undefined" && Boolean((window as any).__TAURI_INTERNALS__);

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">Protection Center & Multi-Surface Enforcement (B13)</h2>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              Unified MIRA Core shared across Desktop ({isTauri ? "Tauri IPC" : "Web/Docker HTTP"}), Browser Guard (DNR), Proxy Guard, and MCP Gateway.
            </p>
          </div>
          <StatusBadge status={kh.e5_status === "ready" ? "READY" : "DEGRADED"} />
        </div>
      </div>

      {/* Protection Center Coverage */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="MIRA Core & Knowledge" value={`rev ${kh.knowledge_revision}`} sub={`${kh.active_evidence_count} evidence · ${kh.entity_count} entities`} tone="teal" />
        <MetricCard label="Browser Guard (MV3)" value="DNR Compiler" sub="Exact/suffix rules · anti-rollback · stale check" tone="good" />
        <MetricCard label="Proxy Guard" value="Explicit Proxy" sub="FULLY_INSPECTED / METADATA_ONLY · QUIC unsupported" tone="warn" />
        <MetricCard label="MCP Gateway" value="Local Stdio" sub="18-step outbound · atomic budget · remote UNSUPPORTED" tone="good" />
      </div>

      {/* Browser Guard, Proxy Guard, MCP Gateway, Runtime & Consent */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-2 text-xs">
          <div className="flex items-center gap-2 font-semibold text-sm">
            <Globe className="h-4 w-4" style={{ color: "var(--accent)" }} aria-hidden="true" />
            Browser Guard (MV3 DeclarativeNetRequest)
          </div>
          <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 space-y-1">
            <div>Compiler: <span className="font-mono">mira-browser-policy</span> (SHA-256 + anti-rollback + quota check)</div>
            <div>State Tracking: Configured vs Installed vs Applicable vs Stale/Unavailable</div>
            <div>Privacy Boundary: Zero default collection of cookies, passwords, or raw history.</div>
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-2 text-xs">
          <div className="flex items-center gap-2 font-semibold text-sm">
            <Terminal className="h-4 w-4" style={{ color: "var(--accent)" }} aria-hidden="true" />
            MCP Gateway & Tool Registry
          </div>
          <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 space-y-1">
            <div>Gateway: <span className="font-mono">mira-mcp-gateway</span> (<span className="font-mono">rmcp 3.12.0</span> stdio upstream)</div>
            <div>Registered Agents: {agents?.agents?.length ?? 0} · Active Tasks: {agents?.tasks?.length ?? 0}</div>
            <div>Controls: Schema-drift hash check, atomic budget pool, inbound prompt-injection withholding.</div>
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-2 text-xs">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 font-semibold text-sm">
              <Cpu className="h-4 w-4" style={{ color: "var(--accent)" }} aria-hidden="true" />
              Runtime Supervisor & Profiles (C10–C14)
            </div>
            {supervisor && (
              <select
                aria-label="Runtime profile"
                value={supervisor.profile}
                onChange={async (e) => {
                  const next = await api.setRuntimeProfile(e.target.value);
                  setSupervisor(next);
                }}
                className="rounded border border-[var(--input-border)] bg-[var(--input-bg)] px-2 py-1 text-xs"
              >
                <option value="lite">Lite</option>
                <option value="adaptive">Adaptive</option>
                <option value="balanced">Balanced</option>
              </select>
            )}
          </div>
          <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 space-y-1">
            <div>E5 Embedding: <span className="font-mono">{kh.e5_status}</span> ({kh.embedding_backend || "none"}) · Residency: <span className="font-mono">{supervisor?.models?.e5?.state || "UNKNOWN"}</span></div>
            <div>Qwen Assessments: {models?.total_invocations ?? 0} · Residency: <span className="font-mono">{supervisor?.models?.qwen?.state || "UNKNOWN"}</span></div>
            <div>Tool Passports: {passports.length} · Pending Approvals: {approvals.filter((x) => x.status === "PENDING").length}</div>
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-2 text-xs">
          <div className="flex items-center gap-2 font-semibold text-sm">
            <ShieldCheck className="h-4 w-4" style={{ color: "var(--accent)" }} aria-hidden="true" />
            Permissions & Explicit Consent
          </div>
          <label className="flex items-center justify-between rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3">
            <span>Keep background daemon active when closing window</span>
            <input type="checkbox" checked={consentBg} onChange={(e) => setConsentBg(e.target.checked)} />
          </label>
          <div className="flex items-center gap-1.5 text-[11px] text-[var(--text-muted)]">
            <Shield className="h-3.5 w-3.5" aria-hidden="true" />
            Root CA auto-install and silent system proxy mutation remain disabled by policy. All counts reflect live SQLite/runtime telemetry (no simulated metrics).
          </div>
          {isTauri && (
            <div className="flex flex-wrap gap-2 pt-1">
              <button
                onClick={async () => {
                  await (window as any).__TAURI_INTERNALS__.invoke("mira_runtime_lifecycle", { action: "restart_core" });
                  await load();
                }}
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1 text-[11px] font-medium hover:border-[var(--accent)]"
              >
                Restart Core Runtime
              </button>
              <button
                onClick={async () => {
                  await (window as any).__TAURI_INTERNALS__.invoke("mira_runtime_lifecycle", { action: "shutdown" });
                }}
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1 text-[11px] font-medium hover:border-[var(--accent)]"
              >
                Graceful Stop Sidecars
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Unified Multi-Surface Activity Filter */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">Unified Surface Event Feed ({events.length} recent)</h3>
          <div className="flex gap-1.5 text-xs">
            {(["all", "browser", "proxy", "mcp"] as SurfaceFilter[]).map((s) => (
              <button
                key={s}
                onClick={() => setSurface(s)}
                aria-pressed={surface === s}
                className={`rounded-lg border px-2.5 py-1 capitalize ${
                  surface === s ? "border-[var(--accent)] bg-[var(--selection-bg)]" : "border-[var(--border-subtle)] bg-[var(--bg-elevated)]"
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>
        <div className="max-h-56 overflow-y-auto space-y-1.5 text-xs">
          {events
            .filter((ev) => surface === "all" || (ev.adapter_identity || "proxy").toLowerCase().includes(surface))
            .slice(0, 12)
            .map((ev) => (
              <div key={ev.event_id} className="flex items-center justify-between rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2">
                <span className="font-mono">{ev.canonical_host} · {ev.http_method}</span>
                <StatusBadge status={effectiveDecision(ev)} />
              </div>
            ))}
        </div>
      </div>
    </div>
  );
}
