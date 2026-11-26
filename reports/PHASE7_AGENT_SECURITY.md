# MIRA Phase 7 — Agent Security Architecture & Summary

**Branch:** `feat/mira-7-integration`  
**Baseline:** `v0.3.0-phase6b` (`abf02ec`)  
**Threat Model:** [THREAT_MODEL.md](../docs/THREAT_MODEL.md)

## Implemented Capabilities

- **A01 Authenticated Agent Identity (`mira/proxy/agent_auth.py`):** SQLite WAL principal registry with constant-time HMAC-SHA256 request verification (`X-MIRA-Agent-Id`, `X-MIRA-Task-Id`, `X-MIRA-Timestamp`, `X-MIRA-Nonce`, `X-MIRA-Agent-Signature`), timestamp skew enforcement, replay protection retaining nonces across the full timestamp acceptance window, revocation/suspension enforcement, and `sanitize_headers_for_telemetry()`.
- **A02 / A10 Versioned Task Manifest & Lifecycle (`mira/policy/task_manifest.py`):** Signed `TaskManifest` store with monotonic lifecycle transitions (`CREATED -> ACTIVE -> COMPLETED/FAILED/EXPIRED/REVOKED`), atomic revocation cascading to active descendants, ancestor validity checks, and strict delegation attenuation across domains, origins, methods, tools, actions, `max_data_class`, `ResourceBudget`, `expires_at`, and `delegation_depth`.
- **A03 Advisory Intent Assessment (`mira/ai/intent.py`, `mira/ai/prompts.py`):** `IntentAssessor` backed by `Qwen3.5-0.8B` (`mira-llm`) or deterministic EN/VI fallback, returning `IntentAssessment` with `advisory_only=True` and EN/VI prompt injection resistance.
- **A04 Task-Scoped Agent Policy (`mira/policy/agent_policy.py`):** `AgentPolicyEngine` composing Auth + Manifest/Lifecycle + Scope + IFC + Atomic Budget Reservation + advisory `IntentAssessment`.
- **A05 Atomic Resource Budget Engine (`mira/policy/budgets.py`):** SQLite `BEGIN IMMEDIATE` pre-execution `reserve()`, `commit()`, and `release()` enforcing `max_requests`, `max_bytes_out`, `max_bytes_in`, `max_external_calls`, `max_writes`, `max_tool_calls`, and `max_duration_seconds`.
- **A06 Information Flow Control (`mira/policy/ifc.py`):** `DataClass` lattice (`PUBLIC < INTERNAL < CONFIDENTIAL < SECRET`, `UNKNOWN` held via `Decision.WARN`), scanning outbound content for secret/confidential markers while preserving `UNKNOWN` hold restrictions.
- **A07 Agent-Aware GraphRAG (`mira/ai/agent_graph.py`, `mira/retrieval.py`):** Privacy-preserving SQLite graph storing keyed HMAC-SHA256 pseudonyms for `agent`, `task`, `tool`, and `data_class` entities with bounded `hops <= 2`, `max_nodes <= 100`, `max_edges <= 256`, and TTL pruning.
- **A08 Controlled Agent & MCP Adapters (`mira/adapters/`):** Fail-closed `ControlledAgentAdapter` and JSON-RPC 2.0 `ControlledMCPAdapter` issuing verifiable `ToolActionReceipt` records.
- **A09 Agent Assurance Dashboard (`mira/dashboard/`, `mira/runtime.py`):** `/api/agents`, `/api/tasks`, `/api/tasks/{task_id}/revoke`, and the Agent Assurance UI tab.
