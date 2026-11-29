import React, { useEffect, useState } from "react";
import { api } from "../api";
import { EmptyState, ErrorBanner, LoadingSkeleton, MetricCard, StatusBadge } from "../components/DesignSystem";

export default function AgentsAdminPage() {
  const [agents, setAgents] = useState<any[]>([]);
  const [tasks, setTasks] = useState<any[]>([]);
  const [sources, setSources] = useState<any[]>([]);
  const [packs, setPacks] = useState<any[]>([]);
  const [exposures, setExposures] = useState<any[]>([]);
  const [settings, setSettings] = useState<any>(null);
  const [adminToken, setAdminToken] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    try {
      setErr("");
      const [a, t, s, p, ex, st] = await Promise.all([
        api.agents(),
        api.tasks(),
        api.knowledgeSources(),
        api.knowledgePacks(),
        api.exposures(),
        api.settings(),
      ]);
      setAgents(a.agents || []);
      setTasks(t.tasks || []);
      setSources(s.sources || []);
      setPacks(p.packs || []);
      setExposures(ex.exposures || []);
      setSettings(st);
    } catch (e: any) {
      setErr(e?.message || "Failed to load admin & agent state");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (err) return <ErrorBanner error={err} onRetry={load} />;
  if (loading) return <LoadingSkeleton rows={6} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4 text-xs">
        <div>
          <h3 className="text-sm font-semibold">Agent Assurance & Governance Control Plane (UI15 / UI16)</h3>
          <p className="text-[var(--text-muted)]">All task & pack revocations require server-side admin authorization.</p>
        </div>
        <input
          type="password"
          value={adminToken}
          onChange={(e) => setAdminToken(e.target.value)}
          placeholder="Optional X-MIRA-Admin-Token..."
          aria-label="Admin token"
          className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5"
        />
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <MetricCard label="Registered Agents" value={agents.length} />
        <MetricCard label="Agent Tasks" value={tasks.length} />
        <MetricCard label="Knowledge Packs" value={packs.length} />
        <MetricCard label="Exposures" value={exposures.length} />
      </div>

      {/* Agent Tasks */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4 space-y-3 text-xs">
        <h4 className="text-sm font-semibold">Active & Historical Agent Tasks</h4>
        {tasks.length === 0 ? (
          <EmptyState title="No agent tasks registered" detail="Authenticated task manifests will appear here with capability scopes and revocation controls." />
        ) : (
          <div className="space-y-2">
            {tasks.map((t) => (
              <div key={t.task_id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-medium">{t.task_id}</span>
                    <StatusBadge status={t.state} />
                  </div>
                  <div className="mt-1 text-[var(--text-muted)]">
                    Agent: {t.agent_id} · Hosts: {(t.allowed_hosts || []).join(", ") || "*"}
                  </div>
                </div>
                {t.state !== "REVOKED" && (
                  <button
                    onClick={async () => {
                      if (!window.confirm(`Revoke task ${t.task_id}?`)) return;
                      try {
                        await api.revokeTask(t.task_id, "admin_ui_revoked", adminToken || undefined);
                        load();
                      } catch (e: any) {
                        setErr(e?.message || "Revoke failed");
                      }
                    }}
                    className="rounded-lg bg-rose-600 px-3 py-1 text-white hover:bg-rose-500"
                  >
                    Revoke Task
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Settings & Boundaries */}
      {settings && (
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4 text-xs space-y-2">
          <h4 className="text-sm font-semibold">Runtime Boundaries & Configuration ({sources.length} Sources)</h4>
          <div className="grid gap-2 md:grid-cols-2 text-[var(--text-muted)]">
            <div>Proxy Bind: <span className="font-mono text-[var(--text-primary)]">{settings.proxy_bind}</span></div>
            <div>Dashboard Bind: <span className="font-mono text-[var(--text-primary)]">{settings.dashboard_bind}</span></div>
            <div>Supported: {(settings.supported_boundaries || []).join(", ")}</div>
            <div>Unsupported: {(settings.unsupported_boundaries || []).join(", ")}</div>
          </div>
        </div>
      )}
    </div>
  );
}
