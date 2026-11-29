# MIRA Intelligence Hub 2.1 — Accessibility & Localization Report (UX11)

**Target:** WCAG 2.2 AA  
**Verified By:** Automated Playwright checks (`frontend/e2e/qa_hub_v21.mjs`), Vitest (`frontend/src/App.test.tsx`), CSS & DOM inspection

## 1. Implemented Accessibility Controls

- **Semantic Landmarks & Roles:** `<nav aria-label="Primary navigation">`, `<nav aria-label="Mobile navigation">`, `<main>`, `role="dialog" aria-modal="true"` on Detail Drawer and Command Palette, `role="alert"` on ErrorBanner, `role="img" aria-label="..."` on ECharts containers.
- **Keyboard Navigation:** Full keyboard tab order, `2px` `:focus-visible` ring (`--focus-ring`), `⌘K` / `Ctrl+K` Command Palette with `Escape` dismissal, keyboard Up/Down/Resize/Show-Hide buttons for Overview widget customization (no drag-only dependency).
- **Motion & Forced Colors:** Supports `prefers-reduced-motion: reduce`, user `reducedMotion` toggle (`data-reduced-motion="true"`), and `@media (forced-colors: active)`.
- **Charts & Color Vision:** Optional ECharts `decal` patterns (`prefs.chartPatterns`) and Okabe-Ito color-vision-friendly categorical palette (`prefs.colorVisionPalette`).
- **Text Scaling & Density:** User-adjustable text scaling (`90%–120%`) and 3 density modes (`compact`, `comfortable`, `spacious`) with zero horizontal overflow across `1280x800`, `1920x1080`, `768x1024`, and `390x844`.
- **Localization (`en` / `vi`):** Centralized `frontend/src/i18n/translations.ts` with `Intl.NumberFormat`; API identifiers, reason codes, and evidence IDs remain canonical.

## 2. Verification & Human Testing Scope Note

- Automated Playwright & Vitest checks verify ARIA labels, roles, keyboard shortcuts, theme switching, localization switching, and responsive reflow.
- Full manual human screen-reader (VoiceOver/NVDA) usability sessions were not conducted by human testers in this automated QA pass; automated task scenarios are explicitly labeled as automated.
