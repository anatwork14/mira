import type { GroupId, NavItem, PageId, Route } from "./types";

/** IA (UI08): WORKSPACE / PROTECTION / INTELLIGENCE / SYSTEM. `legacyTab` = which old page renders inside the new shell. */
export const GROUPS: GroupId[] = ["workspace", "protection", "intelligence", "system"];
export const NAV: NavItem[] = [
  { id: "overview", group: "workspace", icon: "LayoutDashboard", labelKey: "nav.overview", descKey: "nav.desc.overview" },
  { id: "activity", group: "workspace", icon: "Activity", labelKey: "nav.activity", descKey: "nav.desc.activity", legacyTab: "activity" },
  { id: "inbox", group: "workspace", icon: "Inbox", labelKey: "nav.inbox", descKey: "nav.desc.inbox" },
  { id: "web", group: "protection", icon: "Globe", labelKey: "nav.web", descKey: "nav.desc.web", legacyTab: "trust" },
  { id: "ai", group: "protection", icon: "Bot", labelKey: "nav.ai", descKey: "nav.desc.ai" },
  { id: "policies", group: "protection", icon: "ShieldCheck", labelKey: "nav.policies", descKey: "nav.desc.policies", legacyTab: "lab" },
  { id: "knowledge", group: "intelligence", icon: "Network", labelKey: "nav.knowledge", descKey: "nav.desc.knowledge", legacyTab: "graph" },
  { id: "runtime", group: "intelligence", icon: "Cpu", labelKey: "nav.runtime", descKey: "nav.desc.runtime", legacyTab: "platform" },
  { id: "settings", group: "system", icon: "Settings", labelKey: "nav.settings", descKey: "nav.desc.settings", legacyTab: "appearance" },
  { id: "diagnostics", group: "system", icon: "Terminal", labelKey: "nav.diagnostics", descKey: "nav.desc.diagnostics", legacyTab: "logs" },
];
export const PAGE_IDS = new Set<PageId>(["overview", "activity", "inbox", "investigation", "ai", "web", "policies", "knowledge", "runtime", "settings", "diagnostics"]);
/** Old tab ids (#tab=...) -> v3 pages, so existing deep links keep working. */
const OLD_TAB: Record<string, PageId> = { investigation: "investigation", traces: "diagnostics", logs: "diagnostics", trust: "web", graph: "knowledge", lab: "policies", admin: "ai", platform: "runtime", appearance: "settings" };

export function parseHash(hash: string): Route {
  const p = new URLSearchParams(hash.replace(/^#/, "")); const tab = p.get("tab") || "overview";
  const page = (PAGE_IDS.has(tab as PageId) ? tab : OLD_TAB[tab] || "overview") as PageId;
  return { page, eventId: p.get("event") || undefined, caseId: p.get("case") || undefined };
}
export function routeToHash(r: Route): string {
  const p = new URLSearchParams(); p.set("tab", r.page); if (r.eventId) p.set("event", r.eventId); if (r.caseId) p.set("case", r.caseId); return `#${p.toString()}`;
}
export function groupOf(page: PageId): GroupId { if (page === "investigation") return "workspace"; return NAV.find((n) => n.id === page)?.group ?? "workspace"; }
