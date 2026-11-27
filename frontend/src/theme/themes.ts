export type ThemeId =
  | "midnight"
  | "arctic"
  | "obsidian"
  | "deep-ocean"
  | "nordic"
  | "aurora"
  | "paper"
  | "high-contrast";

export type ThemeSelection = ThemeId | "system";
export type DensityMode = "compact" | "comfortable" | "spacious";
export type AccentId = "default" | "teal" | "blue" | "indigo" | "emerald" | "amber";
export type LocaleId = "en" | "vi";

export interface ThemeTokens {
  id: ThemeId;
  name: string;
  description: string;
  colorScheme: "dark" | "light";
  bgApp: string;
  bgSidebar: string;
  bgSurface: string;
  bgElevated: string;
  borderSubtle: string;
  borderStrong: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  accent: string;
  accentHover: string;
  accentContrast: string;
  selectionBg: string;
  focusRing: string;
  disabledBg: string;
  disabledText: string;
  inputBg: string;
  inputBorder: string;
  tooltipBg: string;
  tooltipText: string;
  statusGood: string;
  statusGoodBg: string;
  statusWarn: string;
  statusWarnBg: string;
  statusDanger: string;
  statusDangerBg: string;
  statusNeutral: string;
  statusNeutralBg: string;
  chartSeries: [string, string, string, string, string, string];
  chartGrid: string;
  chartAxis: string;
  graphNodeProduct: string;
  graphNodePublisher: string;
  graphNodeUrl: string;
  graphNodeEvidence: string;
  graphEdge: string;
}

export const COLOR_VISION_PALETTE: [string, string, string, string, string, string] = [
  "#0072B2", // Blue
  "#E69F00", // Orange
  "#009E73", // Bluish green
  "#CC79A7", // Reddish purple
  "#56B4E9", // Sky blue
  "#D55E00", // Vermilion
];

export const VALID_ACCENTS: Record<AccentId, { label: string; dark: string; light: string; contrastDark: string; contrastLight: string }> = {
  default: { label: "Theme Default", dark: "", light: "", contrastDark: "", contrastLight: "" },
  teal: { label: "Teal", dark: "#14b8a6", light: "#0f766e", contrastDark: "#042f2e", contrastLight: "#ffffff" },
  blue: { label: "Blue", dark: "#3b82f6", light: "#1d4ed8", contrastDark: "#ffffff", contrastLight: "#ffffff" },
  indigo: { label: "Violet", dark: "#8b5cf6", light: "#6d28d9", contrastDark: "#ffffff", contrastLight: "#ffffff" },
  emerald: { label: "Emerald", dark: "#10b981", light: "#047857", contrastDark: "#022c22", contrastLight: "#ffffff" },
  amber: { label: "Amber", dark: "#f59e0b", light: "#b45309", contrastDark: "#1c1917", contrastLight: "#ffffff" },
};

export const THEMES: Record<ThemeId, ThemeTokens> = {
  midnight: {
    id: "midnight",
    name: "Midnight",
    description: "Signature navy & teal security workspace",
    colorScheme: "dark",
    bgApp: "#060b16",
    bgSidebar: "#0a1122",
    bgSurface: "#0f172a",
    bgElevated: "#182238",
    borderSubtle: "#1e293b",
    borderStrong: "#334155",
    textPrimary: "#f1f5f9",
    textSecondary: "#cbd5e1",
    textMuted: "#94a3b8",
    accent: "#14b8a6",
    accentHover: "#2dd4bf",
    accentContrast: "#042f2e",
    selectionBg: "rgba(20, 184, 166, 0.16)",
    focusRing: "#2dd4bf",
    disabledBg: "#1e293b",
    disabledText: "#64748b",
    inputBg: "#0b1324",
    inputBorder: "#334155",
    tooltipBg: "#0f172a",
    tooltipText: "#f8fafc",
    statusGood: "#34d399",
    statusGoodBg: "rgba(16, 185, 129, 0.16)",
    statusWarn: "#fbbf24",
    statusWarnBg: "rgba(245, 158, 11, 0.16)",
    statusDanger: "#fb7185",
    statusDangerBg: "rgba(244, 63, 94, 0.16)",
    statusNeutral: "#94a3b8",
    statusNeutralBg: "rgba(148, 163, 184, 0.16)",
    chartSeries: ["#14b8a6", "#38bdf8", "#818cf8", "#34d399", "#fbbf24", "#fb7185"],
    chartGrid: "rgba(148, 163, 184, 0.14)",
    chartAxis: "#94a3b8",
    graphNodeProduct: "#14b8a6",
    graphNodePublisher: "#818cf8",
    graphNodeUrl: "#34d399",
    graphNodeEvidence: "#fbbf24",
    graphEdge: "#475569",
  },
  arctic: {
    id: "arctic",
    name: "Arctic",
    description: "Crisp high-clarity professional light theme",
    colorScheme: "light",
    bgApp: "#f4f7fb",
    bgSidebar: "#ffffff",
    bgSurface: "#ffffff",
    bgElevated: "#eef2f7",
    borderSubtle: "#d4dce6",
    borderStrong: "#94a3b8",
    textPrimary: "#0f172a",
    textSecondary: "#334155",
    textMuted: "#475569",
    accent: "#0f766e",
    accentHover: "#0d9488",
    accentContrast: "#ffffff",
    selectionBg: "rgba(15, 118, 110, 0.12)",
    focusRing: "#0f766e",
    disabledBg: "#e2e8f0",
    disabledText: "#64748b",
    inputBg: "#ffffff",
    inputBorder: "#cbd5e1",
    tooltipBg: "#0f172a",
    tooltipText: "#f8fafc",
    statusGood: "#047857",
    statusGoodBg: "rgba(4, 120, 87, 0.12)",
    statusWarn: "#b45309",
    statusWarnBg: "rgba(180, 83, 9, 0.12)",
    statusDanger: "#be123c",
    statusDangerBg: "rgba(190, 18, 60, 0.12)",
    statusNeutral: "#475569",
    statusNeutralBg: "rgba(71, 85, 105, 0.12)",
    chartSeries: ["#0f766e", "#0369a1", "#4f46e5", "#047857", "#b45309", "#be123c"],
    chartGrid: "rgba(15, 23, 42, 0.09)",
    chartAxis: "#475569",
    graphNodeProduct: "#0f766e",
    graphNodePublisher: "#4f46e5",
    graphNodeUrl: "#047857",
    graphNodeEvidence: "#b45309",
    graphEdge: "#94a3b8",
  },
  obsidian: {
    id: "obsidian",
    name: "Obsidian",
    description: "Focused monochrome dark theme",
    colorScheme: "dark",
    bgApp: "#09090b",
    bgSidebar: "#111113",
    bgSurface: "#141417",
    bgElevated: "#202024",
    borderSubtle: "#27272a",
    borderStrong: "#3f3f46",
    textPrimary: "#fafafa",
    textSecondary: "#d4d4d8",
    textMuted: "#a1a1aa",
    accent: "#e4e4e7",
    accentHover: "#ffffff",
    accentContrast: "#09090b",
    selectionBg: "rgba(228, 228, 231, 0.14)",
    focusRing: "#fafafa",
    disabledBg: "#27272a",
    disabledText: "#71717a",
    inputBg: "#111113",
    inputBorder: "#3f3f46",
    tooltipBg: "#18181b",
    tooltipText: "#fafafa",
    statusGood: "#4ade80",
    statusGoodBg: "rgba(74, 222, 128, 0.14)",
    statusWarn: "#facc15",
    statusWarnBg: "rgba(250, 204, 21, 0.14)",
    statusDanger: "#f87171",
    statusDangerBg: "rgba(248, 113, 113, 0.14)",
    statusNeutral: "#a1a1aa",
    statusNeutralBg: "rgba(161, 161, 170, 0.14)",
    chartSeries: ["#e4e4e7", "#a1a1aa", "#38bdf8", "#4ade80", "#facc15", "#f87171"],
    chartGrid: "rgba(255, 255, 255, 0.1)",
    chartAxis: "#a1a1aa",
    graphNodeProduct: "#e4e4e7",
    graphNodePublisher: "#a1a1aa",
    graphNodeUrl: "#4ade80",
    graphNodeEvidence: "#facc15",
    graphEdge: "#52525b",
  },
  "deep-ocean": {
    id: "deep-ocean",
    name: "Deep Ocean",
    description: "Blue analytical operations theme",
    colorScheme: "dark",
    bgApp: "#040d1a",
    bgSidebar: "#071426",
    bgSurface: "#0b1c33",
    bgElevated: "#122947",
    borderSubtle: "#1b365d",
    borderStrong: "#2b5288",
    textPrimary: "#eff6ff",
    textSecondary: "#bfdbfe",
    textMuted: "#93c5fd",
    accent: "#38bdf8",
    accentHover: "#7dd3fc",
    accentContrast: "#082f49",
    selectionBg: "rgba(56, 189, 248, 0.18)",
    focusRing: "#7dd3fc",
    disabledBg: "#122947",
    disabledText: "#60a5fa",
    inputBg: "#071426",
    inputBorder: "#2b5288",
    tooltipBg: "#071426",
    tooltipText: "#eff6ff",
    statusGood: "#34d399",
    statusGoodBg: "rgba(52, 211, 153, 0.16)",
    statusWarn: "#fbbf24",
    statusWarnBg: "rgba(251, 191, 36, 0.16)",
    statusDanger: "#fb7185",
    statusDangerBg: "rgba(251, 113, 133, 0.16)",
    statusNeutral: "#93c5fd",
    statusNeutralBg: "rgba(147, 197, 253, 0.16)",
    chartSeries: ["#38bdf8", "#60a5fa", "#2dd4bf", "#34d399", "#fbbf24", "#fb7185"],
    chartGrid: "rgba(147, 197, 253, 0.14)",
    chartAxis: "#93c5fd",
    graphNodeProduct: "#38bdf8",
    graphNodePublisher: "#818cf8",
    graphNodeUrl: "#2dd4bf",
    graphNodeEvidence: "#fbbf24",
    graphEdge: "#3b6ba5",
  },
  nordic: {
    id: "nordic",
    name: "Nordic",
    description: "Muted cool slate & frost theme",
    colorScheme: "dark",
    bgApp: "#1f242d",
    bgSidebar: "#262c36",
    bgSurface: "#2c3340",
    bgElevated: "#374050",
    borderSubtle: "#3e4859",
    borderStrong: "#546178",
    textPrimary: "#eceff4",
    textSecondary: "#d8dee9",
    textMuted: "#aeb9cc",
    accent: "#88c0d0",
    accentHover: "#8fbcbb",
    accentContrast: "#1a2029",
    selectionBg: "rgba(136, 192, 208, 0.18)",
    focusRing: "#88c0d0",
    disabledBg: "#374050",
    disabledText: "#7b88a1",
    inputBg: "#232933",
    inputBorder: "#4c566a",
    tooltipBg: "#232933",
    tooltipText: "#eceff4",
    statusGood: "#a3be8c",
    statusGoodBg: "rgba(163, 190, 140, 0.18)",
    statusWarn: "#ebcb8b",
    statusWarnBg: "rgba(235, 203, 139, 0.18)",
    statusDanger: "#e07a84",
    statusDangerBg: "rgba(224, 122, 132, 0.18)",
    statusNeutral: "#aeb9cc",
    statusNeutralBg: "rgba(174, 185, 204, 0.16)",
    chartSeries: ["#88c0d0", "#81a1c1", "#b48ead", "#a3be8c", "#ebcb8b", "#e07a84"],
    chartGrid: "rgba(216, 222, 233, 0.12)",
    chartAxis: "#aeb9cc",
    graphNodeProduct: "#88c0d0",
    graphNodePublisher: "#b48ead",
    graphNodeUrl: "#a3be8c",
    graphNodeEvidence: "#ebcb8b",
    graphEdge: "#64728c",
  },
  aurora: {
    id: "aurora",
    name: "Aurora",
    description: "Violet & teal intelligence research theme",
    colorScheme: "dark",
    bgApp: "#0c0818",
    bgSidebar: "#130d24",
    bgSurface: "#191230",
    bgElevated: "#241b45",
    borderSubtle: "#2e2357",
    borderStrong: "#493787",
    textPrimary: "#f5f3ff",
    textSecondary: "#ddd6fe",
    textMuted: "#b6a6f5",
    accent: "#a78bfa",
    accentHover: "#c4b5fd",
    accentContrast: "#1e103d",
    selectionBg: "rgba(167, 139, 250, 0.2)",
    focusRing: "#c4b5fd",
    disabledBg: "#241b45",
    disabledText: "#7c6bb8",
    inputBg: "#130d24",
    inputBorder: "#493787",
    tooltipBg: "#130d24",
    tooltipText: "#f5f3ff",
    statusGood: "#34d399",
    statusGoodBg: "rgba(52, 211, 153, 0.16)",
    statusWarn: "#fbbf24",
    statusWarnBg: "rgba(251, 191, 36, 0.16)",
    statusDanger: "#fb7185",
    statusDangerBg: "rgba(251, 113, 133, 0.16)",
    statusNeutral: "#b6a6f5",
    statusNeutralBg: "rgba(182, 166, 245, 0.16)",
    chartSeries: ["#a78bfa", "#2dd4bf", "#f472b6", "#34d399", "#fbbf24", "#fb7185"],
    chartGrid: "rgba(221, 214, 254, 0.12)",
    chartAxis: "#b6a6f5",
    graphNodeProduct: "#2dd4bf",
    graphNodePublisher: "#a78bfa",
    graphNodeUrl: "#34d399",
    graphNodeEvidence: "#f472b6",
    graphEdge: "#6b5ca5",
  },
  paper: {
    id: "paper",
    name: "Paper",
    description: "Warm archival daylight theme",
    colorScheme: "light",
    bgApp: "#faf7f2",
    bgSidebar: "#f5efe6",
    bgSurface: "#fffdf9",
    bgElevated: "#efe8dc",
    borderSubtle: "#dfd5c5",
    borderStrong: "#b8aa96",
    textPrimary: "#1f1a14",
    textSecondary: "#443a2e",
    textMuted: "#5e5243",
    accent: "#0f766e",
    accentHover: "#115e59",
    accentContrast: "#ffffff",
    selectionBg: "rgba(15, 118, 110, 0.12)",
    focusRing: "#0f766e",
    disabledBg: "#e6dfd3",
    disabledText: "#7a6f5f",
    inputBg: "#fffdf9",
    inputBorder: "#cbbba4",
    tooltipBg: "#1f1a14",
    tooltipText: "#faf7f2",
    statusGood: "#15803d",
    statusGoodBg: "rgba(21, 128, 61, 0.12)",
    statusWarn: "#b45309",
    statusWarnBg: "rgba(180, 83, 9, 0.12)",
    statusDanger: "#b91c1c",
    statusDangerBg: "rgba(185, 28, 28, 0.12)",
    statusNeutral: "#5e5243",
    statusNeutralBg: "rgba(94, 82, 67, 0.12)",
    chartSeries: ["#0f766e", "#1d4ed8", "#7c3aed", "#15803d", "#b45309", "#b91c1c"],
    chartGrid: "rgba(31, 26, 20, 0.1)",
    chartAxis: "#5e5243",
    graphNodeProduct: "#0f766e",
    graphNodePublisher: "#7c3aed",
    graphNodeUrl: "#15803d",
    graphNodeEvidence: "#b45309",
    graphEdge: "#9c8d79",
  },
  "high-contrast": {
    id: "high-contrast",
    name: "High Contrast",
    description: "Enhanced visual separation (WCAG AAA targets)",
    colorScheme: "dark",
    bgApp: "#000000",
    bgSidebar: "#050505",
    bgSurface: "#0a0a0a",
    bgElevated: "#171717",
    borderSubtle: "#737373",
    borderStrong: "#ffffff",
    textPrimary: "#ffffff",
    textSecondary: "#f5f5f5",
    textMuted: "#e5e5e5",
    accent: "#2dd4bf",
    accentHover: "#5eead4",
    accentContrast: "#000000",
    selectionBg: "rgba(45, 212, 191, 0.25)",
    focusRing: "#fde047",
    disabledBg: "#171717",
    disabledText: "#a3a3a3",
    inputBg: "#000000",
    inputBorder: "#ffffff",
    tooltipBg: "#000000",
    tooltipText: "#ffffff",
    statusGood: "#4ade80",
    statusGoodBg: "rgba(74, 222, 128, 0.22)",
    statusWarn: "#fde047",
    statusWarnBg: "rgba(253, 224, 71, 0.22)",
    statusDanger: "#ff6b81",
    statusDangerBg: "rgba(255, 107, 129, 0.22)",
    statusNeutral: "#e5e5e5",
    statusNeutralBg: "rgba(229, 229, 229, 0.2)",
    chartSeries: ["#2dd4bf", "#60a5fa", "#fde047", "#4ade80", "#f472b6", "#ff6b81"],
    chartGrid: "rgba(255, 255, 255, 0.28)",
    chartAxis: "#ffffff",
    graphNodeProduct: "#2dd4bf",
    graphNodePublisher: "#60a5fa",
    graphNodeUrl: "#4ade80",
    graphNodeEvidence: "#fde047",
    graphEdge: "#d4d4d4",
  },
};

export interface AppearancePrefs {
  version: 1;
  theme: ThemeSelection;
  accent: AccentId;
  density: DensityMode;
  textScale: number;
  sidebarCollapsed: boolean;
  reducedMotion: boolean;
  chartPatterns: boolean;
  colorVisionPalette: boolean;
  locale: LocaleId;
}

export const DEFAULT_APPEARANCE_PREFS: AppearancePrefs = {
  version: 1,
  theme: "midnight",
  accent: "default",
  density: "comfortable",
  textScale: 1,
  sidebarCollapsed: false,
  reducedMotion: false,
  chartPatterns: false,
  colorVisionPalette: false,
  locale: "en",
};

const VALID_THEME_SELECTIONS = new Set<string>([...Object.keys(THEMES), "system"]);
const VALID_DENSITIES = new Set<string>(["compact", "comfortable", "spacious"]);
const VALID_ACCENT_IDS = new Set<string>(Object.keys(VALID_ACCENTS));
const VALID_LOCALES = new Set<string>(["en", "vi"]);

export function validateAppearancePrefs(raw: unknown): AppearancePrefs {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return { ...DEFAULT_APPEARANCE_PREFS };
  }
  const obj = raw as Record<string, unknown>;
  const scaleRaw = typeof obj.textScale === "number" && Number.isFinite(obj.textScale) ? obj.textScale : 1;
  const textScale = Math.round(Math.min(1.2, Math.max(0.9, scaleRaw)) * 100) / 100;

  return {
    version: 1,
    theme: typeof obj.theme === "string" && VALID_THEME_SELECTIONS.has(obj.theme) ? (obj.theme as ThemeSelection) : "midnight",
    accent: typeof obj.accent === "string" && VALID_ACCENT_IDS.has(obj.accent) ? (obj.accent as AccentId) : "default",
    density: typeof obj.density === "string" && VALID_DENSITIES.has(obj.density) ? (obj.density as DensityMode) : "comfortable",
    textScale,
    sidebarCollapsed: Boolean(obj.sidebarCollapsed),
    reducedMotion: Boolean(obj.reducedMotion),
    chartPatterns: Boolean(obj.chartPatterns),
    colorVisionPalette: Boolean(obj.colorVisionPalette),
    locale: typeof obj.locale === "string" && VALID_LOCALES.has(obj.locale) ? (obj.locale as LocaleId) : "en",
  };
}

export function resolveThemeTokens(prefs: AppearancePrefs, systemPrefersDark: boolean): ThemeTokens {
  const effectiveId: ThemeId = prefs.theme === "system" ? (systemPrefersDark ? "midnight" : "arctic") : prefs.theme;
  const base = THEMES[effectiveId] || THEMES.midnight;
  const tokens: ThemeTokens = { ...base };

  if (prefs.accent !== "default" && VALID_ACCENTS[prefs.accent]) {
    const acc = VALID_ACCENTS[prefs.accent];
    tokens.accent = base.colorScheme === "dark" ? acc.dark : acc.light;
    tokens.accentHover = tokens.accent;
    tokens.accentContrast = base.colorScheme === "dark" ? acc.contrastDark : acc.contrastLight;
    tokens.focusRing = tokens.accent;
  }
  if (prefs.colorVisionPalette) {
    tokens.chartSeries = COLOR_VISION_PALETTE;
  }
  return tokens;
}
