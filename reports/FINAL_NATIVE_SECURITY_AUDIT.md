# F10 / F15 — Final Native Security & Privacy Audit

- **Privacy Sanitization (`sanitize_for_retrieval`):** Strips AWS/GitHub/OpenAI/Slack/Google/JWT/KV secrets, `Bearer`/`Basic` auth headers, emails, SSNs, and `MIRA_CANARY_*` tokens **before** reaching `KnowledgeStore.search`, E5 embedding, `llama-server`, or telemetry.
- **Privacy Canary Test:** `test_privacy_canary_stripped_before_retrieval` + `f10_canary_stripped: true` (`0` canary leaks).
- **Proxy & CA Safety:** `ca_auto_installed=False`, explicit consent gate (`MIRA_ENABLE_PROXY=1`), pre-upstream `403` block (`0` unauthorized upstream transmissions).
- **Lifecycle & Orphan Prevention:** `SIGTERM` / `RunEvent::Exit` / tray `quit` terminate all child sidecars (`0` orphaned processes verified via `ps`).
- **Binary & Dylib Isolation:** `0` external `/opt/homebrew`, `/usr/local`, or `/Users/` dylib dependencies; `llama-server` links exclusively to Apple system frameworks/libs.
- **MoMo / Private Data Independence:** `0` matches across bundled `dist/` and `extension/`.
