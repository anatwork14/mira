import React, { Suspense, lazy, useEffect, useState } from "react";
import {
  Activity,
  Command,
  Cpu,
  FlaskConical,
  GitBranch,
  LayoutDashboard,
  Menu,
  Moon,
  Network,
  ShieldCheck,
  Sun,
  Terminal,
  Users,
  X,
} from "lucide-react";
import { api, ExperienceMode, TimeRange } from "./api";
import { LoadingSkeleton, StatusBadge } from "./components/DesignSystem";

const OverviewPage = lazy(() => import("./pages/OverviewPage"));
const ActivityPage = lazy(() => import("./pages/ActivityPage"));
const TrustSoftwarePage = lazy(() => import("./pages/TrustSoftwarePage"));
const KnowledgeGraphPage = lazy(() => import("./pages/KnowledgeGraphPage"));
const TemporalTracePage = lazy(() => import("./pages/TemporalTracePage"));
const DevOpsLogsPage = lazy(() => import("./pages/DevOpsLogsPage"));
const LabInboxPage = lazy(() => import("./pages/LabInboxPage"));
const AgentsAdminPage = lazy(() => import("./pages/AgentsAdminPage"));

const NAV = [
  { id: "overview", label: "Overview", icon: LayoutDashboard, modes: ["personal", "developer", "admin"] },
  { id: "activity", label: "Live Activity", icon: Activity, modes: ["personal", "developer", "admin"] },
  { id: "trust", label: "Trust & Software", icon: ShieldCheck, modes: ["personal", "developer", "admin"] },
  { id: "graph", label: "Knowledge Graph", icon: Network, modes: ["developer", "admin", "personal"] },
  { id: "traces", label: "Temporal & Traces", icon: GitBranch, modes: ["developer", "admin", "personal"] },
  { id: "logs", label: "Logs & AI Metrics", icon: Terminal, modes: ["developer", "admin"] },
  { id: "lab", label: "Lab & Inbox", icon: FlaskConical, modes: ["personal", "developer", "admin"] },
  { id: "admin", label: "Agents & Admin", icon: Users, modes: ["admin", "developer"] },
];

export default function App() {
  const [tab, setTab] = useState("overview");
  const [mode, setMode] = useState<ExperienceMode>("developer");
  const [timeRange, setTimeRange] = useState<TimeRange>("1h");
  const [dark, setDark] = useState(true);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [traceId, setTraceId] = useState<string | undefined>(undefined);
  const [health, setHealth] = useState<any>(null);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  useEffect(() => {
    api.knowledgeHealth().then(setHealth).catch(() => {});
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((v) => !v);
      } else if (e.key === "Escape") {
        setCmdOpen(false);
        setMobileNavOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="flex min-h-screen bg-[var(--bg-primary)] text-[var(--text-primary)]">
      {/* Persistent Sidebar */}
      <aside className="hidden w-60 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-card)] p-4 md:flex">
        <div className="flex items-center gap-2.5 px-2 pb-4 border-b border-[var(--border-subtle)]">
          <Cpu className="h-6 w-6 text-teal-500" />
          <div>
            <div className="text-sm font-bold tracking-tight">MIRA Hub 2.0</div>
            <div className="text-[11px] text-[var(--text-muted)]">v0.8.0-beta.3</div>
          </div>
        </div>
        <nav aria-label="Primary navigation" className="mt-4 flex-1 space-y-1">
          {NAV.filter((n) => n.modes.includes(mode)).map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                  active ? "bg-teal-500/15 text-teal-400" : "text-[var(--text-muted)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                {item.label}
              </button>
            );
          })}
        </nav>
        <div className="mt-4 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 text-[11px] space-y-1">
          <div className="flex items-center justify-between">
            <span className="text-[var(--text-muted)]">E5 Status</span>
            <StatusBadge status={health?.e5_status === "ready" ? "READY" : "DEGRADED"} />
          </div>
          <div className="text-[var(--text-muted)]">KB rev: {health?.knowledge_revision ?? 0}</div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)] bg-[var(--bg-card)] px-5 py-3">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setMobileNavOpen((v) => !v)}
              aria-label="Toggle navigation menu"
              className="rounded-lg border border-[var(--border-subtle)] p-1.5 md:hidden hover:bg-[var(--bg-elevated)]"
            >
              {mobileNavOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
            <button
              onClick={() => setCmdOpen(true)}
              className="inline-flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)]"
            >
              <Command className="h-3.5 w-3.5" /> Jump to workspace... <kbd className="rounded bg-black/20 px-1 text-[10px]">⌘K</kbd>
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as ExperienceMode)}
              aria-label="Experience mode"
              className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5 font-medium"
            >
              <option value="personal">Personal Mode</option>
              <option value="developer">Developer Mode</option>
              <option value="admin">Administrator Mode</option>
            </select>
            <select
              value={timeRange}
              onChange={(e) => setTimeRange(e.target.value as TimeRange)}
              aria-label="Time range"
              className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5"
            >
              <option value="15m">Last 15m</option>
              <option value="1h">Last 1h</option>
              <option value="24h">Last 24h</option>
              <option value="7d">Last 7d</option>
              <option value="30d">Last 30d</option>
            </select>
            <button
              onClick={() => setDark((d) => !d)}
              aria-label="Toggle color theme"
              className="rounded-lg border border-[var(--border-subtle)] p-1.5 hover:bg-[var(--bg-elevated)]"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        {mobileNavOpen && (
          <nav aria-label="Mobile navigation" className="border-b border-[var(--border-subtle)] bg-[var(--bg-card)] p-3 md:hidden">
            <div className="grid grid-cols-2 gap-1.5">
              {NAV.filter((n) => n.modes.includes(mode)).map((item) => (
                <button
                  key={item.id}
                  onClick={() => {
                    setTab(item.id);
                    setMobileNavOpen(false);
                  }}
                  className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium ${
                    tab === item.id ? "bg-teal-500/15 text-teal-400" : "bg-[var(--bg-elevated)] text-[var(--text-muted)]"
                  }`}
                >
                  <item.icon className="h-3.5 w-3.5" /> {item.label}
                </button>
              ))}
            </div>
          </nav>
        )}

        <main className="flex-1 p-5">
          <Suspense fallback={<LoadingSkeleton rows={6} />}>
            {tab === "overview" && <OverviewPage mode={mode} timeRange={timeRange} onNavigate={setTab} />}
            {tab === "activity" && (
              <ActivityPage
                onOpenTrace={(fid) => {
                  setTraceId(fid);
                  setTab("traces");
                }}
              />
            )}
            {tab === "trust" && <TrustSoftwarePage />}
            {tab === "graph" && <KnowledgeGraphPage />}
            {tab === "traces" && <TemporalTracePage initialTraceId={traceId} />}
            {tab === "logs" && <DevOpsLogsPage />}
            {tab === "lab" && <LabInboxPage />}
            {tab === "admin" && <AgentsAdminPage />}
          </Suspense>
        </main>
      </div>

      {/* Command Palette */}
      {cmdOpen && (
        <div role="dialog" aria-modal="true" aria-label="Command palette" className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 pt-24" onClick={() => setCmdOpen(false)}>
          <div className="w-full max-w-md rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <div className="mb-2 text-xs font-semibold text-[var(--text-muted)]">Navigate Workspace</div>
            <div className="space-y-1">
              {NAV.map((n) => (
                <button
                  key={n.id}
                  onClick={() => {
                    setTab(n.id);
                    setCmdOpen(false);
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-xs hover:bg-[var(--bg-elevated)]"
                >
                  <n.icon className="h-4 w-4 text-teal-400" /> {n.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
