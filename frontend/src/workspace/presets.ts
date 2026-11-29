import { TimeRange } from "../api";

export type PresetId = "personal" | "developer" | "admin" | "research";

export interface WidgetConfig {
  id: "kpis" | "timeseries" | "decisions" | "destinations" | "governance" | "diagnostics";
  label: string;
  mandatory?: boolean;
  visible: boolean;
  span: "full" | "half";
}

export interface PresetDefinition {
  id: PresetId;
  labelKey: string;
  defaultTab: string;
  defaultTimeRange: TimeRange;
  showLevel3ByDefault: boolean;
  widgets: WidgetConfig[];
}

export const PRESETS: Record<PresetId, PresetDefinition> = {
  personal: {
    id: "personal",
    labelKey: "preset.personal",
    defaultTab: "overview",
    defaultTimeRange: "24h",
    showLevel3ByDefault: false,
    widgets: [
      { id: "kpis", label: "Protection & Flow Summary", mandatory: true, visible: true, span: "full" },
      { id: "decisions", label: "Policy Decision Distribution", visible: true, span: "half" },
      { id: "destinations", label: "Top Observed Destinations", visible: true, span: "half" },
      { id: "timeseries", label: "Network Activity Time Series", visible: false, span: "full" },
      { id: "governance", label: "Software & Agent Summary", visible: false, span: "full" },
      { id: "diagnostics", label: "Technical Diagnostics & Categories", visible: false, span: "full" },
    ],
  },
  developer: {
    id: "developer",
    labelKey: "preset.developer",
    defaultTab: "overview",
    defaultTimeRange: "1h",
    showLevel3ByDefault: true,
    widgets: [
      { id: "kpis", label: "Pipeline & Latency KPIs", mandatory: true, visible: true, span: "full" },
      { id: "timeseries", label: "Network Activity Time Series", visible: true, span: "full" },
      { id: "decisions", label: "Policy Decision Distribution", visible: true, span: "half" },
      { id: "destinations", label: "Top Observed Destinations", visible: true, span: "half" },
      { id: "diagnostics", label: "Technical Diagnostics & Categories", visible: true, span: "full" },
      { id: "governance", label: "Software & Agent Summary", visible: false, span: "full" },
    ],
  },
  admin: {
    id: "admin",
    labelKey: "preset.admin",
    defaultTab: "overview",
    defaultTimeRange: "24h",
    showLevel3ByDefault: true,
    widgets: [
      { id: "kpis", label: "Security & Enforcement KPIs", mandatory: true, visible: true, span: "full" },
      { id: "governance", label: "Agent Governance & Inbox Summary", visible: true, span: "full" },
      { id: "decisions", label: "Policy Decision Distribution", visible: true, span: "half" },
      { id: "destinations", label: "Top Observed Destinations", visible: true, span: "half" },
      { id: "timeseries", label: "Network Activity Time Series", visible: true, span: "full" },
      { id: "diagnostics", label: "Technical Diagnostics & Categories", visible: true, span: "full" },
    ],
  },
  research: {
    id: "research",
    labelKey: "preset.research",
    defaultTab: "overview",
    defaultTimeRange: "7d",
    showLevel3ByDefault: true,
    widgets: [
      { id: "kpis", label: "Knowledge, E5 & Pipeline KPIs", mandatory: true, visible: true, span: "full" },
      { id: "timeseries", label: "Network Activity Time Series", visible: true, span: "full" },
      { id: "diagnostics", label: "Technical Diagnostics & Categories", visible: true, span: "full" },
      { id: "decisions", label: "Policy Decision Distribution", visible: true, span: "half" },
      { id: "destinations", label: "Top Observed Destinations", visible: true, span: "half" },
      { id: "governance", label: "Software & Agent Summary", visible: true, span: "full" },
    ],
  },
};

const LAYOUT_KEY = "mira.hub.layout.v1";

export function loadSavedWidgets(preset: PresetId): WidgetConfig[] {
  const base = PRESETS[preset].widgets.map((w) => ({ ...w }));
  try {
    const raw = window.localStorage.getItem(LAYOUT_KEY);
    if (!raw) return base;
    const parsed = JSON.parse(raw);
    const saved = parsed?.[preset];
    if (!Array.isArray(saved)) return base;
    const byId = new Map(base.map((w) => [w.id, w]));
    const out: WidgetConfig[] = [];
    for (const item of saved) {
      const def = item && typeof item.id === "string" ? byId.get(item.id) : undefined;
      if (!def) continue;
      out.push({
        ...def,
        visible: def.mandatory ? true : Boolean(item.visible),
        span: item.span === "half" || item.span === "full" ? item.span : def.span,
      });
      byId.delete(def.id);
    }
    for (const rem of byId.values()) out.push(rem);
    return out;
  } catch {
    return base;
  }
}

export function saveWidgets(preset: PresetId, widgets: WidgetConfig[]) {
  try {
    const raw = window.localStorage.getItem(LAYOUT_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    const next = parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
    next[preset] = widgets.map(({ id, visible, span }) => ({ id, visible, span }));
    window.localStorage.setItem(LAYOUT_KEY, JSON.stringify(next));
  } catch {
    // Ignore storage errors
  }
}
