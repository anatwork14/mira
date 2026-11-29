# P0-5 — Does the Tauri CSP block the Hub's API calls? (read-only evidence, no change made)

Author: Sonnet 5.5 · 2026-11-29. **Verdict: CONFIRMED by code reading, byte-level binary check, a behavioural CSP emulation and a live process probe. The only thing not observed is the native window itself (Screen Recording not granted).** No CSP, config, Rust or backend change was made; any fix needs an independent security review (brief).

## 1. What the native window loads
- `desktop/src-tauri/tauri.conf.json`: one window, **no `url`, no `devUrl`**, `build.frontendDist = ../../mira/dashboard/static/dist`.
- `desktop/src-tauri/src/main.rs`: the window comes from config; no `WebviewWindowBuilder`, no `navigate`, no `eval` of an external URL anywhere in the file.
- The built binary (`<frozen>/dist/native-full/MIRA.app/Contents/MacOS/mira-desktop`) contains the same CSP string (`strings`), the same `frontendDist`, and `Resources/dist/{index.html,assets}`.
→ The native window renders the **bundled** SPA (origin `tauri://localhost` on macOS), **not** the core URL. The core sidecar (first free port from 8088) is a separate HTTP server the SPA must call.

## 2. How the SPA calls the backend inside Tauri (`frontend/src/api.ts:reqJson`)
When `window.__TAURI_INTERNALS__` exists:
- `/api/knowledge/health` → IPC `core.health`; `/api/software*` → IPC `software.check`; `/api/lab/trust-calc` → IPC `trust.passport` (IPC `invoke`, allowed).
- **every other `/api/*`** (overview, activity, events, traces, logs, trust, graph, agents, tasks, runtime, governance, inbox, settings, …) → `fetch("http://127.0.0.1:<core_port>" + url)`, where the port comes from the `mira_desktop_info` command.

## 3. The CSP
`default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ipc: http://ipc.localhost; frame-ancestors 'none';`
`connect-src` allows `'self'` (= `tauri://localhost`), `ipc:` and `http://ipc.localhost`. **`http://127.0.0.1:<port>` is not in the list**, so the browser must refuse the `fetch` calls of §2 before they leave the webview.

## 4. Behavioural evidence
**4a. CSP emulation** (`reports/hub_v3/tools/csp_emulation.mjs`, screenshots `reports/hub_v3/native_csp/`): the real built `dist/` served with the *exact* CSP header and a `__TAURI_INTERNALS__` stub whose `mira_desktop_info` returns `http://127.0.0.1:8088`. Result: 14 console CSP violations, e.g. `Connecting to 'http://127.0.0.1:8088/api/overview' violates the following Content Security Policy directive: "connect-src 'self' ipc: http://ipc.localhost". The action has been blocked.`; **0 requests reached the network layer**; the page shows the banner **"Failed to fetch — Retry"** on Overview, Activity and Investigation. (Origin in the emulation is `http://localhost:5190`, not `tauri://localhost`; `'self'` excludes `127.0.0.1` in both cases.)
**4b. Second, independent blocker — CORS.** The backend has no CORS middleware (`grep CORSMiddleware mira/dashboard/app.py mira/runtime.py` = none) and answers a request with `Origin: tauri://localhost` with no `Access-Control-Allow-Origin`. Even if the CSP allowed the URL, a cross-origin read from `tauri://localhost` to `127.0.0.1` would still be refused by the webview. So fixing only the CSP is not enough; any fix must also decide how the SPA reaches the core (IPC proxy for all calls, or CORS + CSP, or the webview navigating to the core origin) — a security-relevant design choice.
**4c. Live probe of the real app** (isolated `HOME`, `MIRA_ENABLE_PROXY=0`): started `mira-desktop` and sampled the sockets of `mira-core-sidecar` every ~0.1–0.4 s for 25 s from its start. The WebKit processes (`WebContent`, `Networking`, `GPU`) were running, yet the core had **only its LISTEN socket and zero client connections** (60/60 samples). Control: a Chromium client loading the same core URL produced ESTABLISHED sockets in 177 samples with the same method. So the native webview did not connect to the core during its first 25 s, consistent with §4a. Limits: I cannot see the window or its console, and sampling can miss sub-100 ms connections; a stricter proof needs a window capture or a Tauri-side console hook.

## 5. Consequence for the redesign
In the installed native app, pages that depend on non-IPC calls (all but health/software/trust-calc) would show errors or empty states, and the sidebar would show DEGRADED. Any Hub V3 native verification (UI23) must run in the real shell; Playwright against the core URL (what the baseline used) does not exercise this path. **Decision needed from the orchestrator/security reviewer** before UI24: how the SPA should reach the core in the packaged app. I have not proposed or applied a CSP change.
