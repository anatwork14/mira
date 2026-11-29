# MIRA Intelligence Hub 2.1 — Performance Comparison (UX12)

**Candidate:** `v0.8.0-beta.4` vs `v0.8.0-beta.3` Baseline  
**Browser Engine:** Playwright Headless Chromium against live Docker Compose (`http://127.0.0.1:8088`)

## 1. Browser & Bundle Measurements

| Metric | `beta.3` Baseline | `beta.4` (Hub 2.1) | Notes |
| --- | --- | --- | --- |
| Initial page load | `695 ms` | `635 ms` | Faster (`-60 ms`) |
| `domInteractive` | `30 ms` | `7 ms` | Pre-hydration script + lean entry |
| `loadEventEnd` | `90 ms` | `15 ms` | Static dist served by FastAPI |
| JS Heap (`usedJSHeapSize`) | `22.0 MB` | `18.4 MB` | `-3.6 MB` |
| Main JS (`gzip`) | `397.79 kB` | `440.65 kB` | Includes ECharts `6.1.0` security upgrade |
| Lazy chunks (`Investigation`, `Appearance`) | N/A | `2.80 kB` / `2.75 kB` gzip | Lazy-loaded on demand |
| Theme-switch latency (`8` themes) | N/A | `32.1, 8.8, 10.5, 8.7, 9.0, 7.8, 8.3, 8.4 ms` | Median `< 9 ms`, zero page reload |
| Vite production build | `2.27 s` | `2.53 s` | `tsc -b && vite build` |

## 2. Backend & Runtime Preservation

- Prebuilt static frontend in `mira/dashboard/static/dist/` with zero Node.js in runtime containers.
- ECharts instances dispose on unmount (`chartRef.current?.dispose()`); Cytoscape updates styles in-place on theme changes without re-creating the graph.
