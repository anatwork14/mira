import type React from "react";

export type Proto = "A" | "B" | "C";
export type Locale = "en" | "vi";
export type PresetId = "personal" | "developer" | "admin" | "research";
export type StateId = "allow" | "hold" | "deny" | "unknown" | "degraded" | "unsupported" | "info" | "neutral";
export type GroupId = "workspace" | "protection" | "intelligence" | "system";

/** Pages of the v3 information architecture (UI08). Redesigned: overview, inbox, investigation (event), ai. The rest reuse legacy pages inside the shell. */
export type PageId = "overview" | "activity" | "inbox" | "investigation" | "ai" | "web" | "policies" | "knowledge" | "runtime" | "settings" | "diagnostics";

export interface Route { page: PageId; eventId?: string; caseId?: string; }

export interface NavItem { id: PageId; group: GroupId; icon: string; labelKey: string; descKey: string; legacyTab?: string; }

export type ConnectionState = "checking" | "connected" | "unreachable";

export interface ShellProps {
  route: Route;
  navigate: (r: Route) => void;
  preset: PresetId;
  setPreset: (p: PresetId) => void;
  locale: Locale;
  setLocale: (l: Locale) => void;
  connection: ConnectionState;
  retryConnection: () => void;
  proto: Proto;
  setProto: (p: Proto) => void;
  showProtoSwitch: boolean;
  children: React.ReactNode;
}

export interface PageProps { navigate: (r: Route) => void; preset: PresetId; locale: Locale; }
export interface EventPageProps extends PageProps { eventId?: string; }
export interface InboxPageProps extends PageProps { caseId?: string; }

/** What each direction (A/B/C) must provide. Data hooks, state mapping and API calls are shared (see data.ts, state.ts). */
export interface Direction {
  Shell: React.ComponentType<ShellProps>;
  Overview: React.ComponentType<PageProps>;
  /** Activity route. A: legacy activity + investigation drawer when eventId is set. B: three-pane investigation. C: legacy list; opening an event goes to `investigation`. */
  Activity: React.ComponentType<EventPageProps>;
  Investigation: React.ComponentType<EventPageProps>;
  Inbox: React.ComponentType<InboxPageProps>;
  AiConnections: React.ComponentType<PageProps>;
}
