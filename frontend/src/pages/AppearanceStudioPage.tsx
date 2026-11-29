import React, { useState } from "react";
import { Check, Download, RotateCcw, Upload } from "lucide-react";
import { useTheme } from "../theme/ThemeContext";
import { AccentId, DensityMode, LocaleId, THEMES, ThemeId, ThemeSelection, VALID_ACCENTS } from "../theme/themes";
import { t } from "../i18n/translations";
import { EChartBox, StatusBadge } from "../components/DesignSystem";

const THEME_LIST: ThemeId[] = ["midnight", "arctic", "obsidian", "deep-ocean", "nordic", "aurora", "paper", "high-contrast"];

export default function AppearanceStudioPage() {
  const { prefs, tokens, systemDark, updatePrefs, resetPrefs, importPrefsJson, exportPrefsJson } = useTheme();
  const [importText, setImportText] = useState("");
  const [importMsg, setImportMsg] = useState<string>("");

  const previewChart = {
    tooltip: { trigger: "axis" },
    grid: { left: 32, right: 12, top: 12, bottom: 22 },
    xAxis: { type: "category", data: ["T-4", "T-3", "T-2", "T-1", "Now"] },
    yAxis: { type: "value" },
    series: [
      { name: "Allow", type: "bar", stack: "a", data: [42, 48, 45, 52, 58] },
      { name: "Hold", type: "bar", stack: "a", data: [3, 2, 4, 2, 1] },
      { name: "Deny", type: "bar", stack: "a", data: [5, 7, 4, 6, 4] },
    ],
  };

  const handleExport = () => {
    const json = exportPrefsJson();
    setImportText(json);
    const blob = new Blob([json], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "mira-appearance-prefs.json";
    a.click();
    URL.revokeObjectURL(url);
    setImportMsg("Exported validated appearance JSON.");
  };

  const handleImport = () => {
    const res = importPrefsJson(importText);
    setImportMsg(res.ok ? "Imported and applied validated preferences." : res.error || "Invalid preferences.");
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
        <div>
          <h2 className="text-lg font-semibold">{t(prefs.locale, "appearance.title")}</h2>
          <p className="mt-1 text-xs text-[var(--text-muted)]">{t(prefs.locale, "appearance.subtitle")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={handleExport}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs font-medium hover:border-[var(--accent)]"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            {t(prefs.locale, "appearance.export")}
          </button>
          <button
            onClick={resetPrefs}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs font-medium hover:border-[var(--accent)]"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            {t(prefs.locale, "appearance.reset")}
          </button>
        </div>
      </div>

      {/* Theme Gallery (8 Built-in + System) */}
      <section aria-label="Theme selection" className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold">Themes ({THEME_LIST.length} built-in + System)</h3>
          <button
            onClick={() => updatePrefs({ theme: "system" })}
            aria-pressed={prefs.theme === "system"}
            className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
              prefs.theme === "system"
                ? "border-[var(--accent)] bg-[var(--selection-bg)] text-[var(--text-primary)]"
                : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-muted)]"
            }`}
          >
            System ({systemDark ? "Midnight" : "Arctic"})
          </button>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {THEME_LIST.map((id) => {
            const th = THEMES[id];
            const selected = prefs.theme === id;
            return (
              <button
                key={id}
                onClick={() => updatePrefs({ theme: id as ThemeSelection })}
                aria-pressed={selected}
                data-theme-card={id}
                className={`flex flex-col rounded-xl border p-3 text-left transition-all ${
                  selected ? "ring-2 ring-[var(--accent)]" : "hover:border-[var(--border-strong)]"
                }`}
                style={{
                  backgroundColor: th.bgSurface,
                  borderColor: selected ? th.accent : th.borderSubtle,
                  color: th.textPrimary,
                }}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold">{th.name}</span>
                  {selected && <Check className="h-4 w-4" style={{ color: th.accent }} aria-hidden="true" />}
                </div>
                <div className="mt-1 text-[11px]" style={{ color: th.textMuted }}>
                  {th.description}
                </div>
                <div className="mt-3 flex items-center gap-1.5">
                  <span className="h-4 w-6 rounded border" style={{ backgroundColor: th.bgApp, borderColor: th.borderSubtle }} />
                  <span className="h-4 w-6 rounded border" style={{ backgroundColor: th.bgElevated, borderColor: th.borderSubtle }} />
                  <span className="h-4 w-6 rounded" style={{ backgroundColor: th.accent }} />
                  <span className="h-4 w-4 rounded-full" style={{ backgroundColor: th.statusGood }} />
                  <span className="h-4 w-4 rounded-full" style={{ backgroundColor: th.statusWarn }} />
                  <span className="h-4 w-4 rounded-full" style={{ backgroundColor: th.statusDanger }} />
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* Controls + Live Preview */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="space-y-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <h3 className="text-sm font-semibold">Layout, Accessibility & Localization</h3>

          <div>
            <div className="mb-1.5 text-xs font-medium text-[var(--text-secondary)]">Accent Override</div>
            <div className="flex flex-wrap gap-2">
              {(Object.keys(VALID_ACCENTS) as AccentId[]).map((aid) => (
                <button
                  key={aid}
                  onClick={() => updatePrefs({ accent: aid })}
                  aria-pressed={prefs.accent === aid}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-medium ${
                    prefs.accent === aid
                      ? "border-[var(--accent)] bg-[var(--selection-bg)] text-[var(--text-primary)]"
                      : "border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-muted)]"
                  }`}
                >
                  {VALID_ACCENTS[aid].label}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block text-xs">
              <span className="mb-1 block font-medium text-[var(--text-secondary)]">Density</span>
              <select
                aria-label="Density"
                value={prefs.density}
                onChange={(e) => updatePrefs({ density: e.target.value as DensityMode })}
                className="w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-bg)] px-2.5 py-1.5"
              >
                <option value="compact">Compact</option>
                <option value="comfortable">Comfortable</option>
                <option value="spacious">Spacious</option>
              </select>
            </label>

            <label className="block text-xs">
              <span className="mb-1 block font-medium text-[var(--text-secondary)]">Language / Ngôn ngữ</span>
              <select
                aria-label="Language"
                value={prefs.locale}
                onChange={(e) => updatePrefs({ locale: e.target.value as LocaleId })}
                className="w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-bg)] px-2.5 py-1.5"
              >
                <option value="en">English (en-US)</option>
                <option value="vi">Tiếng Việt (vi-VN)</option>
              </select>
            </label>
          </div>

          <label className="block text-xs">
            <div className="mb-1 flex justify-between font-medium text-[var(--text-secondary)]">
              <span>Text Scaling</span>
              <span className="tabular-nums">{Math.round(prefs.textScale * 100)}%</span>
            </div>
            <input
              aria-label="Text scaling"
              type="range"
              min={0.9}
              max={1.2}
              step={0.05}
              value={prefs.textScale}
              onChange={(e) => updatePrefs({ textScale: parseFloat(e.target.value) })}
              className="w-full accent-[var(--accent)]"
            />
          </label>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs">
            <label className="flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2">
              <input
                type="checkbox"
                checked={prefs.sidebarCollapsed}
                onChange={(e) => updatePrefs({ sidebarCollapsed: e.target.checked })}
              />
              <span>Collapse sidebar</span>
            </label>
            <label className="flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2">
              <input
                type="checkbox"
                checked={prefs.reducedMotion}
                onChange={(e) => updatePrefs({ reducedMotion: e.target.checked })}
              />
              <span>Reduced motion</span>
            </label>
            <label className="flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2">
              <input
                type="checkbox"
                checked={prefs.chartPatterns}
                onChange={(e) => updatePrefs({ chartPatterns: e.target.checked })}
              />
              <span>Chart accessibility patterns</span>
            </label>
            <label className="flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2">
              <input
                type="checkbox"
                checked={prefs.colorVisionPalette}
                onChange={(e) => updatePrefs({ colorVisionPalette: e.target.checked })}
              />
              <span>Color-vision-friendly palette</span>
            </label>
          </div>
        </div>

        <div className="space-y-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">Live Theme Preview ({tokens.name})</h3>
            <div className="flex gap-1.5">
              <StatusBadge status="ALLOW" />
              <StatusBadge status="WARN" />
              <StatusBadge status="DENY" />
            </div>
          </div>
          <EChartBox option={previewChart} height={190} ariaLabel="Live appearance chart preview" />
          <div className="space-y-2 border-t border-[var(--border-subtle)] pt-3">
            <label className="block text-xs font-medium text-[var(--text-secondary)]">
              Validated Preference JSON (Import / Export)
              <textarea
                aria-label="Preference JSON"
                rows={4}
                value={importText}
                onChange={(e) => setImportText(e.target.value)}
                placeholder='{"theme":"aurora","density":"compact","locale":"vi"}'
                className="mt-1 w-full rounded-lg border border-[var(--input-border)] bg-[var(--input-bg)] p-2 font-mono text-[11px]"
              />
            </label>
            <div className="flex items-center justify-between gap-2">
              <button
                onClick={handleImport}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs font-medium text-[var(--accent-contrast)]"
              >
                <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                {t(prefs.locale, "appearance.import")}
              </button>
              {importMsg && <span className="text-xs text-[var(--text-muted)]">{importMsg}</span>}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
