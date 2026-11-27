# MIRA Intelligence Hub 2.1 — Multi-Theme Engine

## 1. Built-in Themes (8 + System)

| Theme ID | Name | Mode | Character |
| --- | --- | --- | --- |
| `midnight` | Midnight | Dark | Signature navy & teal workspace (default dark) |
| `arctic` | Arctic | Light | High-clarity professional light workspace (default light) |
| `obsidian` | Obsidian | Dark | Focused monochrome dark |
| `deep-ocean` | Deep Ocean | Dark | Blue analytical operations |
| `nordic` | Nordic | Dark | Muted cool slate & frost |
| `aurora` | Aurora | Dark | Violet & teal intelligence research |
| `paper` | Paper | Light | Warm archival daylight |
| `high-contrast` | High Contrast | Dark | Enhanced border & luminance separation |
| `system` | System | Auto | Follows `prefers-color-scheme` (`midnight` / `arctic`) |

## 2. Persistence, Anti-Flash & Validation

- Pre-hydration inline script in `frontend/index.html` reads `mira.hub.appearance.v1` and sets `data-theme`, `dark` class, and `color-scheme` before first paint.
- `validateAppearancePrefs()` in `frontend/src/theme/themes.ts` strictly validates theme IDs, accent IDs, density, locale, boolean flags, and clamps `textScale` to `[0.9, 1.2]`. Malformed payloads or injected strings fall back safely to defaults.
- Theme switches update CSS custom properties in `< 35 ms` with zero page reload, zero SSE reconnect, and zero navigation loss.
