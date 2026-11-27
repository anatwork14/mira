import React, { Suspense, lazy, useEffect, useState } from "react";
import {
  Activity,
  Command,
  Cpu,
  FlaskConical,
  GitBranch,
  LayoutDashboard,
  Menu,
  Network,
  Palette,
  SearchCode,
  ShieldCheck,
  Terminal,
  Users,
  X,
} from "lucide-react";
import { api, TimeRange } from "./api";
import { LoadingSkeleton, StatusBadge } from "./components/DesignSystem";
import { useTheme } from "./theme/ThemeContext";
import { THEMES, ThemeId, ThemeSelection } from "./theme/themes";
import { PRESETS, PresetId } from "./workspace/presets";
import { t } from "./i18n/translations";

const OverviewPage = lazy(() => import("./pages/OverviewPage"));
const ActivityPage = lazy(() => import("./pages/ActivityPage"));
const InvestigationPage = lazy(() => import("./pages/InvestigationPage"));
const TrustSoftwarePage = lazy(() => import("./pages/TrustSoftwarePage"));
const KnowledgeGraphPage = lazy(() => import("./pages/KnowledgeGraphPage"));
const TemporalTracePage = lazy(() => import("./pages/TemporalTracePage"));
const DevOpsLogsPage = lazy(() => import("./pages/DevOpsLogsPage"));
const LabInboxPage = lazy(() => import("./pages/LabInboxPage"));
const AgentsAdminPage = lazy(() => import("./pages/AgentsAdminPage"));
const PlatformControlPage = lazy(() => import("./pages/PlatformControlPage"));
const AppearanceStudioPage = lazy(() => import("./pages/AppearanceStudioPage"));

interface NavItem {
  id: string;
  labelKey: string;
  group: "monitor" | "investigate" | "intelligence" | "govern";
  icon: any;
  presets: PresetId[];
}

const NAV: NavItem[] = [
  { id: "overview", labelKey: "nav.overview", group: "monitor", icon: LayoutDashboard, presets: ["personal", "developer", "admin", "research"] },
  { id: "activity", labelKey: "nav.activity", group: "monitor", icon: Activity, presets: ["personal", "developer", "admin", "research"] },
  { id: "investigation", labelKey: "nav.investigation", group: "investigate", icon: SearchCode, presets: ["personal", "developer", "admin", "research"] },
  { id: "traces", labelKey: "nav.traces", group: "investigate", icon: GitBranch, presets: ["developer", "admin", "research", "personal"] },
  { id: "logs", labelKey: "nav.logs", group: "investigate", icon: Terminal, presets: ["developer", "admin", "research"] },
  { id: "trust", labelKey: "nav.trust", group: "intelligence", icon: ShieldCheck, presets: ["personal", "developer", "admin", "research"] },
  { id: "graph", labelKey: "nav.graph", group: "intelligence", icon: Network, presets: ["developer", "admin", "research", "personal"] },
  { id: "lab", labelKey: "nav.lab", group: "intelligence", icon: FlaskConical, presets: ["personal", "developer", "admin", "research"] },
  { id: "admin", labelKey: "nav.admin", group: "govern", icon: Users, presets: ["admin", "developer", "research"] },
  { id: "platform", labelKey: "nav.platform", group: "govern", icon: Cpu, presets: ["personal", "developer", "admin", "research"] },
  { id: "appearance", labelKey: "nav.appearance", group: "govern", icon: Palette, presets: ["personal", "developer", "admin", "research"] },
];

export default function App() {
  const { prefs, tokens, updatePrefs } = useTheme();
  const [tab, setTab] = useState<string>(() => {
    const h = window.location.hash.replace(/^#/, "");
    const params = new URLSearchParams(h);
    return params.get("tab") || "overview";
  });
  const [preset, setPreset] = useState<PresetId>("developer");
  const [timeRange, setTimeRange] = useState<TimeRange>(PRESETS.developer.defaultTimeRange);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [traceId, setTraceId] = useState<string | undefined>(undefined);
  const [eventId, setEventId] = useState<string | undefined>(undefined);
  const [graphQuery, setGraphQuery] = useState<string | undefined>(undefined);
  const [health, setHealth] = useState<any>(null);

  useEffect(() => {
    api.knowledgeHealth().then(setHealth).catch(() => {});
  }, []);

  useEffect(() => {
    const onPop = () => {
      const params = new URLSearchParams(window.location.hash.replace(/^#/, ""));
      const nextTab = params.get("tab");
      if (nextTab) setTab(nextTab);
      const nextEv = params.get("event");
      if (nextEv) setEventId(nextEv);
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const navigate = (nextTab: string, nextEventId?: string) => {
    setTab(nextTab);
    if (nextEventId) setEventId(nextEventId);
    const params = new URLSearchParams();
    params.set("tab", nextTab);
    if (nextEventId) params.set("event", nextEventId);
    window.history.pushState(null, "", `#${params.toString()}`);
  };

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

  const visibleNav = NAV.filter((n) => n.presets.includes(preset));

  return (
    <div className="flex min-h-screen bg-[var(--bg-app)] text-[var(--text-primary)]">
      {/* Persistent Sidebar */}
      <aside className={`hidden flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-sidebar)] p-3 md:flex transition-all ${prefs.sidebarCollapsed ? "w-16" : "w-60"}`}>
        <div className="flex items-center gap-2.5 px-2 pb-3 border-b border-[var(--border-subtle)]">
          <Cpu className="h-6 w-6 shrink-0" style={{ color: "var(--accent)" }} aria-hidden="true" />
          {!prefs.sidebarCollapsed && (
            <div>
              <div className="text-sm font-bold tracking-tight">{t(prefs.locale, "app.title")}</div>
              <div className="text-[11px] text-[var(--text-muted)]">{t(prefs.locale, "app.version")}</div>
            </div>
          )}
        </div>
        <nav aria-label="Primary navigation" className="mt-3 flex-1 space-y-1">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            const label = t(prefs.locale, item.labelKey);
            return (
              <button
                key={item.id}
                onClick={() => navigate(item.id)}
                title={label}
                aria-current={active ? "page" : undefined}
                className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors ${
                  active ? "bg-[var(--selection-bg)] text-[var(--text-primary)]" : "text-[var(--text-muted)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]"
                }`}
                style={active ? { color: "var(--accent)" } : undefined}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!prefs.sidebarCollapsed && <span className="truncate">{label}</span>}
              </button>
            );
          })}
        </nav>
        {!prefs.sidebarCollapsed && (
          <div className="mt-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 text-[11px] space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-[var(--text-muted)]">E5 Status</span>
              <StatusBadge status={health?.e5_status === "ready" ? "READY" : "DEGRADED"} />
            </div>
            <div className="text-[var(--text-muted)]">KB rev: {health?.knowledge_revision ?? 0}</div>
          </div>
        )}
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-2.5">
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
              <Command className="h-3.5 w-3.5" aria-hidden="true" /> {t(prefs.locale, "app.jump")}{" "}
              <kbd className="rounded border border-[var(--border-subtle)] px-1 text-[10px]">⌘K</kbd>
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={preset}
              onChange={(e) => {
                const next = e.target.value as PresetId;
                setPreset(next);
                setTimeRange(PRESETS[next].defaultTimeRange);
              }}
              aria-label="Workspace preset"
              className="rounded-lg border border-[var(--input-border)] bg-[var(--input-bg)] px-2.5 py-1.5 font-medium"
            >
              <option value="personal">{t(prefs.locale, "preset.personal")}</option>
              <option value="developer">{t(prefs.locale, "preset.developer")}</option>
              <option value="admin">{t(prefs.locale, "preset.admin")}</option>
              <option value="research">{t(prefs.locale, "preset.research")}</option>
            </select>
            <select
              value={timeRange}
              onChange={(e) => setTimeRange(e.target.value as TimeRange)}
              aria-label="Time range"
              className="rounded-lg border border-[var(--input-border)] bg-[var(--input-bg)] px-2.5 py-1.5"
            >
              <option value="15m">Last 15m</option>
              <option value="1h">Last 1h</option>
              <option value="24h">Last 24h</option>
              <option value="7d">Last 7d</option>
              <option value="30d">Last 30d</option>
            </select>
            <select
              value={prefs.theme}
              onChange={(e) => updatePrefs({ theme: e.target.value as ThemeSelection })}
              aria-label="Color theme"
              className="rounded-lg border border-[var(--input-border)] bg-[var(--input-bg)] px-2.5 py-1.5"
            >
              <option value="system">System</option>
              {(Object.keys(THEMES) as ThemeId[]).map((tid) => (
                <option key={tid} value={tid}>
                  {THEMES[tid].name}
                </option>
              ))}
            </select>
            <button
              onClick={() => navigate("appearance")}
              aria-label="Open Appearance Studio"
              title={tokens.name}
              className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-1.5 hover:border-[var(--accent)]"
            >
              <Palette className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </header>

        {mobileNavOpen && (
          <nav aria-label="Mobile navigation" className="border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 md:hidden">
            <div className="grid grid-cols-2 gap-1.5">
              {visibleNav.map((item) => (
                <button
                  key={item.id}
                  onClick={() => {
                    navigate(item.id);
                    setMobileNavOpen(false);
                  }}
                  className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium ${
                    tab === item.id ? "bg-[var(--selection-bg)]" : "bg-[var(--bg-elevated)] text-[var(--text-muted)]"
                  }`}
                  style={tab === item.id ? { color: "var(--accent)" } : undefined}
                >
                  <item.icon className="h-3.5 w-3.5" aria-hidden="true" /> {t(prefs.locale, item.labelKey)}
                </button>
              ))}
            </div>
          </nav>
        )}

        <main className="flex-1 p-5">
          <Suspense fallback={<LoadingSkeleton rows={6} />}>
            {tab === "overview" && <OverviewPage preset={preset} timeRange={timeRange} onNavigate={navigate} />}
            {tab === "activity" && (
              <ActivityPage
                onOpenTrace={(fid) => {
                  setTraceId(fid);
                  setEventId(fid);
                  navigate("investigation", fid);
                }}
              />
            )}
            {tab === "investigation" && (
              <InvestigationPage
                initialEventId={eventId}
                onNavigateGraph={(q) => {
                  setGraphQuery(q);
                  navigate("graph");
                }}
              />
            )}
            {tab === "trust" && <TrustSoftwarePage />}
            {tab === "graph" && <KnowledgeGraphPage initialQuery={graphQuery} />}
            {tab === "traces" && <TemporalTracePage initialTraceId={traceId} />}
            {tab === "logs" && <DevOpsLogsPage />}
            {tab === "lab" && <LabInboxPage />}
            {tab === "admin" && <AgentsAdminPage />}
            {tab === "platform" && <PlatformControlPage />}
            {tab === "appearance" && <AppearanceStudioPage />}
          </Suspense>
        </main>
      </div>

      {/* Command Palette */}
      {cmdOpen && (
        <div role="dialog" aria-modal="true" aria-label="Command palette" className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 pt-24" onClick={() => setCmdOpen(false)}>
          <div className="w-full max-w-md rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <div className="mb-2 text-xs font-semibold text-[var(--text-muted)]">Navigate Workspace</div>
            <div className="space-y-1">
              {NAV.map((n) => (
                <button
                  key={n.id}
                  onClick={() => {
                    navigate(n.id);
                    setCmdOpen(false);
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-xs hover:bg-[var(--bg-elevated)]"
                >
                  <n.icon className="h-4 w-4" style={{ color: "var(--accent)" }} aria-hidden="true" /> {t(prefs.locale, n.labelKey)}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
