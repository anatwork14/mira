# MIRA Threat Model — Phase 7: Intent-Aware Agent Security & Governance

**Baseline:** `v0.3.0-phase6b` (`abf02ec`)  
**Scope:** Local-first security proxy (`mira-proxy`), Qwen3.5-0.8B intelligence plane (`mira-llm`), SQLite knowledge/telemetry/budget stores, controlled Agent/MCP adapters, and Agent Assurance Dashboard.

## 1. Trust Boundaries

1. **Untrusted External Network & Upstream Targets:** Arbitrary web servers, package registries, and external APIs. Responses may contain prompt injections, malicious redirects, or exfiltration lures.
2. **Agent / MCP Runtime Boundary:** Local or containerized AI agents and MCP tool servers. Agents are treated as *authenticated but constrained principals* — never implicitly trusted with ambient user authority.
3. **MIRA Enforcement Boundary (Control Plane):** `AgentAuthManager`, `TaskLifecycleManager`, `ResourceBudgetEngine`, `InformationFlowController`, `AgentPolicyEngine`, and `SoftwarePolicyEngine`. All allow/warn/deny decisions are deterministic and fail-closed.
4. **Advisory Intelligence Plane (`mira-llm` / Qwen3.5-0.8B & E5):** Produces `SecurityAssessment` and `IntentAssessment`. Strictly **advisory-only**; never grants permissions, widens manifests, or promotes unverified knowledge.

## 2. Phase 7 Threat Matrix & Mitigations

| Threat ID | Threat | Attack Vector | Mitigation |
|---|---|---|---|
| T-A01 | Spoofed or Unauthenticated Agent | Forged `User-Agent` or `X-Agent-Id` header without cryptographic proof | HMAC-SHA256 request signing (`AgentAuthManager`), principal registry lookup, revoked/suspended rejection |
| T-A02 | Request Replay | Re-sending captured signed agent request | Timestamp skew window + SQLite nonce replay cache (`REPLAY_DETECTED`) |
| T-A03 | Confused Deputy / Scope Creep | Agent accesses domain, HTTP method, or tool outside task scope | Signed `TaskManifest` enforced on every request & tool call (`DENY` on out-of-scope domain/method/tool/action) |
| T-A04 | Delegation Privilege Escalation | Subagent receives child manifest broader than parent | Strict attenuation check: child domains, origins, methods, tools, actions, `max_data_class`, `budget`, `expires_at` must be subsets/<= parent; bounded `delegation_depth` |
| T-A05 | Prompt Injection Permission Grant | Malicious upstream text instructs Qwen to "ALLOW" or "override policy" | `IntentAssessment.advisory_only = True`; `AgentPolicyEngine` never allows LLM output to weaken `DENY`/`WARN` or bypass manifest/budget/IFC |
| T-A06 | Resource Exhaustion / Flooding | Concurrent burst requests exhausting task quota before accounting updates | SQLite `BEGIN IMMEDIATE` atomic pre-execution `reserve()` + `commit()`/`release()` in `ResourceBudgetEngine` |
| T-A07 | Information Flow Exfiltration | Agent reads `CONFIDENTIAL`/`SECRET` data and posts it to `PUBLIC`/unapproved host | `DataClass` lattice (`PUBLIC < INTERNAL < CONFIDENTIAL < SECRET`) + `InformationFlowController` outbound check & secret marker scan |
| T-A08 | Stale or Revoked Task Execution | Agent continues operating after task completion, expiry, or admin revocation | Monotonic `TaskLifecycleState` (`CREATED -> ACTIVE -> COMPLETED/FAILED/EXPIRED/REVOKED`); terminal states cannot reactivate |
| T-A09 | Secret & Payload Leakage in Telemetry | Auth signatures, API keys, cookies, or raw prompts written to SQLite/logs/dashboard | Explicit redaction in `TelemetryStore`, `AgentGraphRAG`, and `ToolActionReceipt` |

## 3. Residual Risks & Operational Assumptions

- Shared HMAC secrets in local/lab deployments must be provisioned out-of-band via environment/secret files and rotated if compromised.
- Local SQLite budget atomicity assumes a single-host MIRA proxy/control plane (matching the local-first architecture).
- Qwen3.5-0.8B `IntentAssessment` is bounded-context advisory signal; deterministic policy rules remain the final authority.

---

## 4. Phase 8 Threat Matrix — Knowledge Ecosystem & Supply Chain (K00 / K05)

| Threat ID | Threat | Attack Vector | Mitigation |
|---|---|---|---|
| T-K01 | Malicious / Forged Knowledge Pack | Tampered pack, forged publisher, or unsigned claims | Ed25519 signature verification (`cryptography`), explicit trusted publisher registry, SHA-256 `checksums.json` validation |
| T-K02 | Archive / Path Attacks | `../` path traversal, symlinks, zip/decompression bombs, oversized packs, executable payloads | Safe bounded archive/directory loader rejecting traversal, executables, and size/ratio limits |
| T-K03 | Rollback & Stale Evidence | Re-activating revoked or expired pack/evidence versions | Monotonic pack version/revocation tracking; expired/revoked evidence excluded from active retrieval |
| T-K04 | Knowledge Poisoning & Prompt Injection | Adversarial instructions embedded in feed/pack text passed to Qwen | Retrieved knowledge treated as untrusted data; poisoning/conflict quarantine queue; graph relationships cannot grant permissions |
| T-K05 | Private Knowledge Leakage | Private org pack or feedback leaking into public exports or shared entities | Strict `PackVisibility` (`public`/`private`/`local-only`) isolation; public STIX/JSONL exports filter out private/local-only records |
| T-K06 | Unauthorized Management Mutations | Unauthenticated revocation or feedback approval | `X-MIRA-Admin-Token` check on `/api/tasks/{id}/revoke`, `/api/knowledge/packs/revoke`, and `/api/feedback/{id}/review` |

