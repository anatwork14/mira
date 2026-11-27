// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import App from "./App";
import { ThemeProvider } from "./theme/ThemeContext";
import { DEFAULT_APPEARANCE_PREFS, THEMES, validateAppearancePrefs } from "./theme/themes";
import { loadSavedWidgets, saveWidgets } from "./workspace/presets";
import { formatDurationMs, t } from "./i18n/translations";

const memStore: Record<string, string> = {};
afterEach(() => {
  cleanup();
  Object.keys(memStore).forEach((k) => delete memStore[k]);
});

beforeEach(() => {
  vi.stubGlobal("localStorage", {
    getItem: (k: string) => (k in memStore ? memStore[k] : null),
    setItem: (k: string, v: string) => {
      memStore[k] = String(v);
    },
    removeItem: (k: string) => {
      delete memStore[k];
    },
    clear: () => {
      Object.keys(memStore).forEach((k) => delete memStore[k]);
    },
  });
  vi.stubGlobal(
    "fetch",
    vi.fn(() =>
      Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve({
            metrics: {
              total_flows: 0,
              forwarded_requests: 0,
              delivered_responses: 0,
              blocked_requests: 0,
              withheld_responses: 0,
              warn_count: 0,
              model_invocations: 0,
              decision_cache_hits: 0,
              telemetry_db_bytes: 0,
              p50_latency_ms: 0,
              p95_latency_ms: 0,
            },
            events: [],
            cases: [],
            agents: [],
            knowledge_revision: 167,
            active_evidence_count: 167,
            embedded_evidence_count: 37,
            e5_status: "ready",
          }),
      })
    )
  );
});

describe("MIRA Intelligence Hub 2.1", () => {
  it("renders shell, workspace preset switcher, and 8-theme selector", () => {
    render(
      <ThemeProvider>
        <App />
      </ThemeProvider>
    );
    expect(screen.getByText("MIRA Hub 2.1")).toBeTruthy();

    const presetSelect = screen.getByLabelText("Workspace preset") as HTMLSelectElement;
    expect(presetSelect.value).toBe("developer");
    fireEvent.change(presetSelect, { target: { value: "research" } });
    expect(presetSelect.value).toBe("research");

    const themeSelect = screen.getByLabelText("Color theme") as HTMLSelectElement;
    fireEvent.change(themeSelect, { target: { value: "arctic" } });
    expect(document.documentElement.dataset.theme).toBe("arctic");
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    fireEvent.change(themeSelect, { target: { value: "high-contrast" } });
    expect(document.documentElement.dataset.theme).toBe("high-contrast");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });

  it("validates appearance preferences safely and rejects malicious or out-of-range values", () => {
    expect(Object.keys(THEMES)).toHaveLength(8);
    const bad = validateAppearancePrefs({
      theme: "<script>alert(1)</script>",
      accent: "evil",
      density: "huge",
      textScale: 99,
      locale: "xx",
    });
    expect(bad.theme).toBe("midnight");
    expect(bad.accent).toBe("default");
    expect(bad.density).toBe("comfortable");
    expect(bad.textScale).toBe(1.2);
    expect(bad.locale).toBe("en");
    expect(validateAppearancePrefs(null)).toEqual(DEFAULT_APPEARANCE_PREFS);
  });

  it("enforces mandatory widgets in customizable workspace presets", () => {
    const initial = loadSavedWidgets("personal");
    const mutated = initial.map((w) => ({ ...w, visible: false }));
    saveWidgets("personal", mutated);
    const reloaded = loadSavedWidgets("personal");
    const kpis = reloaded.find((w) => w.id === "kpis");
    expect(kpis?.visible).toBe(true);
  });

  it("supports English and Vietnamese localization without altering canonical codes", () => {
    expect(t("en", "nav.overview")).toBe("Overview");
    expect(t("vi", "nav.overview")).toBe("Tổng quan");
    expect(formatDurationMs("en", 1.25)).toContain("1.25 ms");
  });
});
