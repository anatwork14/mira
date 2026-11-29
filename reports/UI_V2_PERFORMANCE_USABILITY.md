# MIRA Intelligence Hub 2.0 — Performance & Usability (UI19)

- **Frontend Bundle (`vite build`):**
  - `index.html`: `0.66 kB` (`0.42 kB` gzip)
  - `index.css`: `24.82 kB` (`5.29 kB` gzip)
  - Lazy workspace chunks: `3.77 kB` – `7.76 kB` (`1.46 kB` – `2.48 kB` gzip) per page; `KnowledgeGraphPage` (Cytoscape) `455.87 kB` (`146.15 kB` gzip); core `index.js` `1,205.31 kB` (`397.52 kB` gzip).
- **Accessibility & UX:** Keyboard-accessible controls, visible `:focus-visible` teal rings, `prefers-reduced-motion` support, `aria-label` attributes, and non-color icons (`CheckCircle2`, `AlertTriangle`, `ShieldAlert`, `HelpCircle`) alongside status text.
- **Limitation:** Automated Vitest + FastAPI TestClient + live Docker verification executed; no human-subject UX study was conducted (honestly reported per UI19).
