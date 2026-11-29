# MIRA AI Agent & MCP Security

1. **Authenticated Agent Identity (`mira/proxy/agent_auth.py`):** HMAC-SHA256 request signing (`X-MIRA-Agent-Id`, `X-MIRA-Task-Id`, `X-MIRA-Timestamp`, `X-MIRA-Nonce`, `X-MIRA-Agent-Signature`) with replay protection and revocation.
2. **Task Manifest & Delegation Attenuation (`mira/policy/task_manifest.py`):** Signed `TaskManifest` with monotonic lifecycle (`CREATED -> ACTIVE -> COMPLETED/FAILED/EXPIRED/REVOKED`), atomic descendant revocation, and strict child scope/budget attenuation.
3. **Atomic Resource Budgets (`mira/policy/budgets.py`):** SQLite `BEGIN IMMEDIATE` pre-execution reservations preventing concurrent overspend.
4. **Information Flow Control (`mira/policy/ifc.py`):** `DataClass` lattice (`PUBLIC < INTERNAL < CONFIDENTIAL < SECRET`, `UNKNOWN` held via `WARN`).
5. **Advisory-Only Intent (`mira/ai/intent.py`):** `IntentAssessment.advisory_only = True`; Qwen never grants permissions or weakens `DENY`/`WARN`.
6. **Controlled Adapters (`mira/adapters/`):** `ControlledAgentAdapter` and JSON-RPC 2.0 `ControlledMCPAdapter` failing closed.
