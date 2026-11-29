# HUB V3 — Typography (UI04) — DATA SECTION (draft, measurements only)

Author: Sonnet 5.5 · 2026-11-29 · Status: **data for Opus's decision; no choice is made here.** Lab: `reports/hub_v3/typography/lab/` (page `index.html`, `measure.mjs`), screenshots `reports/hub_v3/typography/screens/`, raw numbers `reports/hub_v3/typography/measurements.json`.

## 1. What was tested
Three variants rendered by the same page with identical real UI strings (Vietnamese from the app's own dictionary + English), the same semantic scale and the same JetBrains Mono for code/identifiers:
- **A** Be Vietnam Pro · **B** Inter · **C** system stack (`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", sans-serif`; resolves to `.SF NS` on this Mac).
Content: display/page-title/section-title/subsection/body/body-small/label/caption/metric tokens, bold runs (400/500/600/700), a 5-row decision table with numerals (`1,25`, `10,56`) and mono columns, a JSON/hash code block, a mixed VI + identifier sentence, and a tone-mark stress line (`Ếch ơi, Ặng Ữ Ở Ỡ Ỳ Ỵ Ẫ Ổ Ộ Ẳ`). Rendered at **100% / 110% / 125%** (root font-size 16 / 17.6 / 20 px), dark and light, at 1440 and 1024 px wide, plus three-column comparison sheets.
Token scale used (px at 100%): display 32/1.2/600 · page-title 24/1.3/600 · section-title 18/1.35/600 · subsection 16/1.4/600 · body 15/1.55/400 · body-small 14/1.5/400 · label 13/1.4/500 · caption 12/1.4/400 · metric 28/1.1/600 tabular · code 13/1.5 mono. (Lab values, not a proposal.)

## 2. Bundled fonts (pinned, local, no CDN)
| Family | Package (exact) | Subsets / weights in lab | License |
|---|---|---|---|
| Be Vietnam Pro | `@fontsource/be-vietnam-pro@5.3.0` | woff2 latin + vietnamese, 400/500/600/700 | SIL OFL 1.1 (Be Vietnam Pro Project Authors) |
| Inter | `@fontsource/inter@5.3.0` | woff2 latin + vietnamese, 400/500/600/700 | SIL OFL 1.1 (The Inter Project Authors) |
| JetBrains Mono | `@fontsource/jetbrains-mono@5.3.0` | woff2 latin + vietnamese, 400/500/700 | SIL OFL 1.1 (JetBrains Mono Project Authors) |
License texts: `lab/fonts/*/LICENSE-OFL.txt`; provenance: `lab/fonts/VERSIONS.md`. `latin-ext` is not bundled. Variable builds (`@fontsource-variable/inter@5.3.0` 48,256 B latin + 10,252 B vietnamese; `@fontsource-variable/jetbrains-mono@5.3.0` 40,404 + 7,504 B) were sized but not used. Fonts are loaded with `unicode-range`, so a page downloads only the subsets it renders.

## 3. File sizes actually downloaded (woff2, one page at 100%)
| | A Be Vietnam Pro | B Inter | C System |
|---|---|---|---|
| woff2 total | **156,760 B** | **138,200 B** | **21,168 B** |
| files | 9 | 9 | 1 (JetBrains Mono latin 400 only) |
Per file:
- A (Be Vietnam Pro): latin-600 22032, JBM-latin-400 21168, latin-400 21168, latin-700 22152, vietnamese-400 11532, latin-500 21892, vietnamese-700 12468, vietnamese-600 12176, vietnamese-500 12172
- B (Inter): latin-600 24452, JBM-latin-400 21168, latin-400 23664, vietnamese-400 4972, latin-700 24356, vietnamese-700 5104, vietnamese-600 5100, latin-500 24272, vietnamese-500 5112
Weights actually used by the page: 400, 500, 600, 700 (+ JetBrains Mono 400). Dropping 700 would remove ≈34,620 B (A) / ≈29,460 B (B). Page load + `document.fonts.ready` ≈ 0.8 s in all three on localhost (dominated by the test harness, not discriminating).

## 4. Glyph metrics (canvas, 100 px, Chromium; em units)
| | A | B | C (.SF NS) |
|---|---|---|---|
| cap height | 0.74 | 0.728 | 0.705 |
| x-height | 0.53 | 0.546 | 0.508 |
| x-height / cap-height | 0.716 | 0.75 | 0.721 |
| tallest tone-stack ink above baseline (Ế Ậ Ỗ Ổ Ẫ Ặ Ữ Ở Ỡ Ẳ Ầ Ẩ Ỷ) | 1.199 | 1.105 | 0.957 |
| deepest descender ink (ợ ự ị ỵ ặ ậ g y p j Q) | 0.227 | 0.216 | 0.192 |
| **min. line-height with no ink clipping for tone marks** (ink asc + desc) | 1.426 | 1.321 | 1.149 |
Reading: the ink of stacked-tone capitals is much taller than the cap height in A (1.20 em) than in C (0.96 em). With a fixed-height, `overflow:hidden` single line (table cells, truncated titles, badges), line-heights below the "min no-clip" value shave the top of tone marks.

### 4a. Ink gap to the line box for the worst glyphs, per token (px; top / bottom; **negative = ink exceeds the line box**)
| token | A Be Vietnam Pro | B Inter | C System |
|---|---|---|---|
| display | -7.68 / -0.48 | -4.68 / 0.78 | 0.64 / 0.54 |
| page-title | -4.56 / 0.84 | -2.43 / 1.91 | 1.68 / 1.53 |
| section-title | -3.22 / 1.33 | -1.25 / 1.76 | 1.46 / 1.59 |
| subsection | -2.24 / 1.36 | -0.49 / 1.74 | 1.91 / 1.58 |
| body | -0.86 / 2.72 | 0.55 / 2.89 | 3.27 / 2.34 |
| body-small | -1.29 / 2.32 | 0.53 / 1.98 | 2.6 / 1.94 |
| label | -1.59 / 1.06 | -0.26 / 1.29 | 1.67 / 1.21 |
| caption | -1.49 / 1.18 | -0.36 / 1.31 | 1.42 / 1.27 |
| metric | -8.12 / -1.82 | -5.55 / -0.66 | -0.84 / -0.92 |
These are geometry computations from real glyph extents, not a claim of a visible defect: ink only disappears if the container clips (`overflow:hidden`, `text-overflow`, fixed-height controls). Whether marks collide with the line above in normal flow was not measured separately.

## 5. Horizontal density (same strings, 15 px / 400, canvas)
| | A | B | C |
|---|---|---|---|
| VI sentence width (px) | 776.2 | 768.4 | 739.1 |
| EN sentence width (px) | 713.3 | 692.6 | 666.2 |
| label 13 px / 500 width (px) | 246.1 | 242.5 | 241.4 |
Relative to C: A is ≈5% wider on the VI sentence and ≈7% on EN; B is ≈4% / ≈4%. In the 1440 px single-variant page the body paragraph wraps to 2 lines in A and 1 in B/C.

## 6. Numerals in tables (`font-variant-numeric: tabular-nums`)
| width of "1111" vs "0000" at 28 px/600 | A | B | C |
|---|---|---|---|
| default | 46.48 vs 77.52 | 47.36 vs 73.89 | 53.92 vs 73.13 |
| tabular-nums | 46.48 vs 77.52 | 72.47 vs 72.47 | 72.41 vs 72.41 |
**In this bundled build of Be Vietnam Pro, `tabular-nums` has no effect** (digits stay proportional: "1111" ≠ "0000"), so right-aligned numeric columns will not line up digit-for-digit; Inter and the system font switch to equal-width figures. Whether another Be Vietnam Pro build/subset provides `tnum` was not investigated (the Fontsource subset keeps OpenType layout features for Inter, so subsetting alone does not explain it). A mono face (JetBrains Mono) remains an option for numeric columns in any variant.

## 7. Scale behaviour (page height px / table row height px; dark; same content)
| viewport | text scale | A | B | C |
|---|---|---|---|---|
| 1440 px | 100% | 1052 / 38 | 1029 / 38 | 1029 / 38 |
| 1440 px | 110% | 1182 / 41.7 | 1181 / 41.7 | 1157 / 41.7 |
| 1440 px | 125% | 1341 / 47.3 | 1341 / 47.3 | 1341 / 47.3 |
| 1024 px | 100% | 1076 / 38 | 1076 / 38 | 1076 / 38 |
| 1024 px | 110% | 1182 / 41.7 | 1181 / 41.7 | 1182 / 41.7 |
| 1024 px | 125% | 1404 / 47.3 | 1404 / 47.3 | 1365 / 47.3 |
No horizontal page overflow occurred in any variant at 100/110/125% at 1440 or 1024 px. Row height grows 38 → 41.7 → 47.3 px with scale in all variants. System stack is shorter at 1024/125% (1,365 vs 1,404 px) because of its narrower glyphs.

## 8. Platform font evidence (CDP `getPlatformFontsForNode`)
A body → `Be Vietnam Pro (bundled)`; B body → `Inter (bundled)`; C body → `.SF NS (system)`; mono cells → `JetBrains Mono (bundled)` in all. So A/B really render the bundled files and C really depends on the OS.

## 9. Limits of this data (read before deciding)
- Measured in **headless Chromium** on macOS. The shipped shell uses **WKWebView**; text metrics are expected to be close but glyph rasterisation, `text-rendering`, and font-feature handling are not identical. Final verification must be done in the installed Tauri app (UI23/UI24).
- Only the macOS system font was measured for C. On Windows/Linux the stack falls to Segoe UI / Roboto / Noto Sans, which were **not** measured.
- No human reading-comfort study; no claim about which face "looks better". Screenshots are for Opus to look at (`screens/compare_A-B-C_100_dark.png`, `compare_A-B-C_100_light.png`, `compare_A-B-C_125_dark.png`, per-variant 100/110/125 dark, 100/125 light, 125 at 1024 px).
- Fonts are bundled for the lab only; nothing was added to `frontend/` yet. Adopting a face needs: files + licenses in the app, `@font-face` with `font-display`, preload of the 2–3 critical files, and replacing `index.css`'s `Inter, -apple-system…` declaration that currently names Inter without bundling it.
- Baseline reference: the current app declares `Inter` but does not bundle it, so it renders `.SF NS` / `Menlo` (see `FRONTEND_ARCHITECTURE_NOTES.md` §3).
