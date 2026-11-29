# Hub V3 — Tauri CSP / core-access security review package (document only; NOTHING in the repo was changed)

Author: Sonnet 5.5 · 2026-11-29 · For: independent security review (brief: any CSP/IPC change needs one). Evidence: `reports/hub_v3/NATIVE_CSP_P0-5_EVIDENCE.md` (+ `tools/csp_emulation.mjs`, `native_csp/*.png`).

## 1. Problem (confirmed)
The packaged app loads the bundled SPA (`tauri://localhost`). In Tauri mode `frontend/src/api.ts:reqJson` sends only 3 calls over IPC (`core.health`, `software.check`, `trust.passport`); **every other `/api/*` is `fetch("http://127.0.0.1:<core_port>" + path)`**. Two independent blockers:
1. **CSP** `connect-src 'self' ipc: http://ipc.localhost` does not allow `http://127.0.0.1:<port>` (emulation: 14 violations, 0 requests sent, UI "Failed to fetch").
2. **CORS**: the core sends no `Access-Control-Allow-Origin`; a cross-origin read from `tauri://localhost` would be refused even with a relaxed CSP.
Live probe of the real app: zero webview connections to its core in 25 s (control client: 177 ESTABLISHED samples). Not observed directly: the window itself (Screen Recording not granted).
Related gap found in the same CSP: **no `font-src`** (falls back to `default-src 'self'`), so `data:` fonts are blocked. Frontend-side fix already committed (`assetsInlineLimit: 0`); no CSP change needed for that.

## 2. Options (none applied)
| | Change | Security effect | Verdict |
|---|---|---|---|
| **A. Core-request IPC command (recommended minimal)** | New Tauri command `mira_core_http(method, path, body, headers)` in `main.rs`; SPA routes every `/api/*` through it (extends the existing IPC pattern). **CSP and `capabilities/default.json` (`core:default`) unchanged.** | Webview can still only talk to `self`/IPC. SSRF surface = one command, forced to the core base URL held in Rust state. No CORS needed. | **Recommend** |
| B. Widen CSP `connect-src http://127.0.0.1:*` + CORS for `tauri://localhost` | CSP + backend change | Any script in the webview can reach ANY local service on ANY loopback port (databases, dev servers, the daemon's HTTP if any). Core must emit CORS. | Reject (wider blast radius than A) |
| C. Navigate the webview to the core origin | Window `url` = `http://127.0.0.1:<port>` | Page then governed by the dashboard's own CSP (`connect-src 'self'`); but Tauri IPC is not exposed to remote origins unless remote-capability is granted (lifecycle commands lost, or a dangerous remote IPC grant). Dynamic port ⇒ config must be set at runtime. | Reject (loses/expands IPC trust) |
| D. Pin one fixed port + exact CSP origin | `connect-src http://127.0.0.1:18088` + CORS | Narrower than B but port collisions break the app; CORS still needed. | Fallback only |

## 3. Proposed minimal change (Option A) — spec for the reviewer
**Rust (`desktop/src-tauri/src/main.rs`)**: `#[tauri::command] async fn mira_core_http(req: CoreHttpRequest, state) -> Result<CoreHttpResponse, String>` where
- target = `format!("{core_url}{path}")` with `core_url` read ONLY from `RuntimeSupervisorState` (never from JS);
- `path` must match `^/api/[A-Za-z0-9._~!$&'()*+,;=:@%/?-]*$`, start with `/api/`, contain no `//`, no `..`, no `\`, no `#`, no scheme/authority characters; length ≤ 2048;
- method ∈ {GET, POST}; body ≤ 1 MiB; response ≤ 8 MiB; timeout 10 s; no redirects followed;
- forwarded headers: `Content-Type: application/json` and `X-MIRA-Admin-Token` only; no cookies/Authorization; response headers not returned except status + body;
- logs path + status, never body or token.
**SPA (`frontend/src/api.ts`)**: in the Tauri branch replace `fetch(base+url)` by `invoke("mira_core_http", {...})`; keep the existing 3 IPC routes. No CSP or config edit.
**Out of scope**: the proxy sidecar consent gate (`MIRA_ENABLE_PROXY`), daemon IPC token (`MIRA_IPC_TOKEN` default `mira-local-dev-token` — see risk R3).

## 4. Risks and residual issues
- **R1** The command is callable by any script running in the webview (same trust as today's `mira_ipc_call`). XSS in the SPA would reach the core API (incl. admin endpoints if the token is known). Mitigations: strict CSP stays; token is entered by the user, kept in memory; core endpoints already require the admin token for mutations.
- **R2** Path-validation bugs = SSRF to core only (base URL fixed), not to arbitrary hosts. Needs fuzz/negative tests.
- **R3** Pre-existing: `daemon_ipc_token()` falls back to the literal `mira-local-dev-token`; `MIRA_ADMIN_TOKEN` is optional (mutations are open when unset, `_require_admin`). Not introduced by this change; flag for the same review.
- **R4** Large responses/streams: `/api/activity/stream` (SSE) cannot go through a request/response command; the Hub would need polling in the native app (prototype B already polls).
- **R5** Verification gap: I cannot view the native window; acceptance must use a Tauri-side capture or maintainer-granted Screen Recording.

## 5. Test plan (for after approval)
1. **Rust unit tests**: path validator accepts `/api/health`, `/api/events/evt-1?x=1`; rejects `http://x`, `//x`, `/api/../etc`, `/apix`, `\\`, `%2e%2e` decoding tricks, control chars, > 2048; method/body/size limits; redirect refusal; header allowlist.
2. **Integration (packaged app, isolated `HOME`)**: launch; assert core receives client connections (the probe in the evidence doc: >0 ESTABLISHED from the WebKit process / webview requests in core logs); every Hub page loads data (11 legacy + 4 redesigned) — screenshot via Tauri-side capture.
3. **Negative**: from the webview console, `fetch("https://example.com")` and `fetch("http://127.0.0.1:<other port>")` must still be blocked by CSP; `invoke("mira_core_http", {path:"http://evil"})` rejected; admin mutation without token → 401 propagated.
4. **Regression**: existing Rust tests, 365 Python tests, `qualify_live`, native lifecycle checks; CSP string byte-identical before/after (hash it).
5. **Security review sign-off** recorded before UI24 packaging.

## 6. Decision requested
Approve Option A (or choose another) and assign the reviewer. Until then the packaged app's non-IPC pages are non-functional (baseline), and Hub V3 native acceptance is blocked on this.
