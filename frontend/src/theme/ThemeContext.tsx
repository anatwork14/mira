import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import {
  AppearancePrefs,
  DEFAULT_APPEARANCE_PREFS,
  resolveThemeTokens,
  ThemeTokens,
  validateAppearancePrefs,
} from "./themes";

const STORAGE_KEY = "mira.hub.appearance.v1";

interface ThemeContextValue {
  prefs: AppearancePrefs;
  tokens: ThemeTokens;
  systemDark: boolean;
  updatePrefs: (patch: Partial<AppearancePrefs>) => void;
  resetPrefs: () => void;
  importPrefsJson: (rawJson: string) => { ok: boolean; error?: string };
  exportPrefsJson: () => string;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

function readStoredPrefs(): AppearancePrefs {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return { ...DEFAULT_APPEARANCE_PREFS };
    return validateAppearancePrefs(JSON.parse(raw));
  } catch {
    return { ...DEFAULT_APPEARANCE_PREFS };
  }
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [prefs, setPrefs] = useState<AppearancePrefs>(() => readStoredPrefs());
  const [systemDark, setSystemDark] = useState<boolean>(() => {
    try {
      return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? true;
    } catch {
      return true;
    }
  });

  useEffect(() => {
    const mq = window.matchMedia?.("(prefers-color-scheme: dark)");
    if (!mq) return;
    const onChange = (e: MediaQueryListEvent) => setSystemDark(e.matches);
    mq.addEventListener?.("change", onChange);
    return () => mq.removeEventListener?.("change", onChange);
  }, []);

  const tokens = useMemo(() => resolveThemeTokens(prefs, systemDark), [prefs, systemDark]);

  useEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = tokens.id;
    root.dataset.density = prefs.density;
    root.dataset.reducedMotion = prefs.reducedMotion ? "true" : "false";
    root.classList.toggle("dark", tokens.colorScheme === "dark");
    root.style.colorScheme = tokens.colorScheme;
    root.style.fontSize = `${Math.round(prefs.textScale * 16)}px`;

    const vars: Record<string, string> = {
      "--bg-primary": tokens.bgApp,
      "--bg-app": tokens.bgApp,
      "--bg-sidebar": tokens.bgSidebar,
      "--bg-card": tokens.bgSurface,
      "--bg-surface": tokens.bgSurface,
      "--bg-elevated": tokens.bgElevated,
      "--border-subtle": tokens.borderSubtle,
      "--border-strong": tokens.borderStrong,
      "--text-primary": tokens.textPrimary,
      "--text-secondary": tokens.textSecondary,
      "--text-muted": tokens.textMuted,
      "--accent": tokens.accent,
      "--accent-teal": tokens.accent,
      "--accent-hover": tokens.accentHover,
      "--accent-contrast": tokens.accentContrast,
      "--selection-bg": tokens.selectionBg,
      "--focus-ring": tokens.focusRing,
      "--disabled-bg": tokens.disabledBg,
      "--disabled-text": tokens.disabledText,
      "--input-bg": tokens.inputBg,
      "--input-border": tokens.inputBorder,
      "--tooltip-bg": tokens.tooltipBg,
      "--tooltip-text": tokens.tooltipText,
      "--status-good": tokens.statusGood,
      "--status-good-bg": tokens.statusGoodBg,
      "--status-warn": tokens.statusWarn,
      "--status-warn-bg": tokens.statusWarnBg,
      "--status-danger": tokens.statusDanger,
      "--status-danger-bg": tokens.statusDangerBg,
      "--status-neutral": tokens.statusNeutral,
      "--status-neutral-bg": tokens.statusNeutralBg,
    };
    Object.entries(vars).forEach(([k, v]) => root.style.setProperty(k, v));

    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
    } catch {
      // Ignore storage quota / privacy mode failures
    }
  }, [prefs, tokens]);

  const updatePrefs = (patch: Partial<AppearancePrefs>) => {
    setPrefs((prev) => validateAppearancePrefs({ ...prev, ...patch }));
  };

  const resetPrefs = () => {
    setPrefs({ ...DEFAULT_APPEARANCE_PREFS });
  };

  const importPrefsJson = (rawJson: string): { ok: boolean; error?: string } => {
    try {
      if (rawJson.length > 8192) return { ok: false, error: "Preference payload exceeds 8 KB limit." };
      const parsed = JSON.parse(rawJson);
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
        return { ok: false, error: "Invalid JSON object." };
      }
      setPrefs(validateAppearancePrefs(parsed));
      return { ok: true };
    } catch {
      return { ok: false, error: "Malformed JSON." };
    }
  };

  const exportPrefsJson = () => JSON.stringify(prefs, null, 2);

  return (
    <ThemeContext.Provider value={{ prefs, tokens, systemDark, updatePrefs, resetPrefs, importPrefsJson, exportPrefsJson }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error("useTheme must be used inside ThemeProvider");
  return ctx;
}
