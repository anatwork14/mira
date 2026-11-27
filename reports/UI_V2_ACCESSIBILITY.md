# MIRA Intelligence Hub 2.0 — Accessibility Review

**Candidate:** `v0.8.0-beta.3`  
**Verification:** Automated ARIA/keyboard checks in `frontend/e2e/qa_hub_v2.mjs` + `frontend/src/App.tsx` inspection

## 1. Semantic Structure & Keyboard Navigation

- **Landmarks & Navigation:**
  - Persistent desktop sidebar uses `<nav aria-label="Primary navigation">`.
  - Mobile drawer uses `<nav aria-label="Mobile navigation">` toggled by `<button aria-label="Toggle navigation menu">`.
  - Main workspace wrapped in `<main>`.
- **Dialogs & Overlays:**
  - Event Detail Drawer uses `role="dialog"`.
  - Command Palette (`⌘K`) updated with `role="dialog" aria-modal="true" aria-label="Command palette"` and `Escape` dismissal.
- **Form Controls & Accessible Labels:**
  - `aria-label="Experience mode"`, `aria-label="Time range"`, `aria-label="Toggle color theme"`, `aria-label="Search software catalog"`, `aria-label="Retrieval mode"`.
  - Decorative Lucide icons inside sidebar buttons marked `aria-hidden="true"`.
- **Responsive Reflow:**
  - Zero horizontal scrolling (`scrollWidth <= innerWidth`) across `1280x800`, `1920x1080`, `768x1024`, and `390x844`.
- **Human Testing Scope Note:**
  - Automated Playwright checks verify ARIA roles, accessible labels, keyboard shortcuts (`Control+k`, `Escape`), and responsive reflow; manual screen-reader (VoiceOver/NVDA) usability testing was not performed by humans in this automated QA pass.
