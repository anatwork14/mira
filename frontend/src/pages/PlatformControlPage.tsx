import React, { useEffect, useState } from "react";
import { Cpu, Globe, Shield, ShieldCheck, Terminal } from "lucide-react";
import { api } from "../api";
import { ErrorBanner, LoadingSkeleton, MetricCard, StatusBadge } from "../components/DesignSystem";

export default function PlatformControlPage() {
  const [kh, setKh] = useState<any>(null);
  const [models, setModels] = useState<any>(null);
  const [agents, setAgents] = useState<any>(null);
  const [err, setErr] = useState("");
  const [consentBg, setConsentBg] = useState(true);

  const load = async () => {
    try {
      setErr("");
      const [k, m, a] = await Promise.all([api.knowledgeHealth(), api.modelMetrics(), api.agents()]);
      setKh(k);
      setModels(m);
      setAgents(a);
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
            <h2 className="text-lg font-semibold">Protection Center & Native Platform Surfaces (D13)</h2>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              Unified MIRA Core shared across Desktop ({isTauri ? "Tauri IPC" : "Web/Docker HTTP"}), Browser Companion, Proxy Guard, and MCP Server.
            </p>
          </div>
          <StatusBadge status={kh.e5_status === "ready" ? "READY" : "DEGRADED"} />
        </div>
      </div>

      {/* Protection Center Coverage */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="MIRA Core & Knowledge" value={`rev ${kh.knowledge_revision}`} sub={`${kh.active_evidence_count} evidence · ${kh.entity_count} entities`} tone="teal" />
        <MetricCard label="Browser Companion" value="MV3 Ready" sub="Native Messaging -> mira-daemon" tone="good" />
        <MetricCard label="MCP Intelligence" value="13 Tools" sub="rmcp stdio -> shared Core" tone="good" />
        <MetricCard label="HTTP/HTTPS Proxy" value="Explicit Proxy" sub="QUIC/pinned TLS unsupported" tone="warn" />
      </div>

      {/* Browser Connections, AI Connections, Runtime Manager, Permissions */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-2 text-xs">
          <div className="flex items-center gap-2 font-semibold text-sm">
            <Globe className="h-4 w-4" style={{ color: "var(--accent)" }} aria-hidden="true" />
            Browser Connections (MV3 + Native Messaging)
          </div>
          <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 space-y-1">
            <div>Host Binary: <span className="font-mono">mira-native-host</span> (4-byte length-prefixed JSON)</div>
            <div>Permission Profiles: Minimal · Browser Guard · Enhanced · Proxy Guard</div>
            <div>Privacy Boundary: Zero default collection of cookies, passwords, or raw history.</div>
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-2 text-xs">
          <div className="flex items-center gap-2 font-semibold text-sm">
            <Terminal className="h-4 w-4" style={{ color: "var(--accent)" }} aria-hidden="true" />
            AI & MCP Connections
          </div>
          <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 space-y-1">
            <div>Server: <span className="font-mono">mira-mcp-server</span> (official <span className="font-mono">rmcp</span> stdio SDK)</div>
            <div>Registered Agents: {agents?.agents?.length ?? 0} · Active Tasks: {agents?.tasks?.length ?? 0}</div>
            <div>Shared Runtime: Connects via <span className="font-mono">mira-daemon</span> (no duplicate models).</div>
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 space-y-2 text-xs">
          <div className="flex items-center gap-2 font-semibold text-sm">
            <Cpu className="h-4 w-4" style={{ color: "var(--accent)" }} aria-hidden="true" />
            Runtime Manager (Shared Qwen & E5)
          </div>
          <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 space-y-1">
            <div>E5 Embedding: <span className="font-mono">{kh.e5_status}</span> ({kh.embedding_backend || "none"})</div>
            <div>Model Revision: <span className="font-mono">{kh.model_revision || "unloaded"}</span></div>
            <div>Qwen Assessments: {models?.total_invocations ?? 0} · Cache Hits: {models?.cache_hits ?? 0}</div>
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
            Root CA auto-install and silent system proxy mutation remain disabled by policy.
          </div>
        </div>
      </div>
    </div>
  );
}
