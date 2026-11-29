# MCP Gateway Qualification (B07, B09, B10, B11, B12)

**Crate:** `native/crates/mira-mcp-gateway` (`rmcp 3.12.0` server + child-process stdio upstream client)  
**Controlled Upstream:** `mira-mcp-synthetic-upstream` with target-side counter (`MIRA_UPSTREAM_COUNTER_FILE`)

## E2E Verification (`scripts/qualify_milestone_b.py` & `cargo test`)
- **Authorized Call:** `DISPATCHED` -> `COMPLETED` (`target_counter` incremented).
- **Out-of-Scope Resource (`doc://secret/keys`):** `NOT_DISPATCHED` -> `BLOCKED_BEFORE_DISPATCH` (`RESOURCE_OUT_OF_SCOPE`), target counter unchanged.
- **Replay Nonce (`n1`):** `NOT_DISPATCHED` -> `REPLAY_NONCE_REJECTED`, target counter unchanged.
- **Concurrent Budget Pool (`max_budget=3`):** 5 concurrent threads -> exactly 2/3 permitted calls succeeded (`BUDGET_EXHAUSTED` on excess); E2E call #4 blocked (`target_counter` stayed at `3`).
- **Inbound Result Inspection (`mode="inject"`):** `DISPATCHED` -> `RESULT_WITHHELD` (`PROMPT_INJECTION_SIGNAL`, `SECRET_EXPOSURE_WITHHELD`), explicitly preserving that upstream executed (`target_counter` incremented).
- **Remote MCP Gate (B12):** Explicitly marked `UNSUPPORTED` (`remote_streamable_http: "UNSUPPORTED"`) until OAuth audience/issuer & SSRF redirect validation are separately qualified.
