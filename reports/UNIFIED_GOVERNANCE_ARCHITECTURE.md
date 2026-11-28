# Unified Governance Architecture (C01)

**Core Principle:** One authoritative policy and governance system (Python MIRA Core + `mira/governance.py`), multiple enforcement points (Proxy, Browser DNR, Rust Daemon, MCP Gateway, Desktop UI).

## Canonical Ownership Matrix

| Security State | Authoritative Owner | Read Interfaces | Mutation Interfaces | Persistence | Enforcement Adapters |
| --- | --- | --- | --- | --- | --- |
| Policy Rules & Revisions | `mira/policy/engine.py` | Core HTTP `/api/policy/*`, IPC | Admin-token gated API | `knowledge.db` / config | `mira-proxy`, `mira-browser-policy`, `mira-mcp-gateway` |
| Canonical Principals & Capabilities | `mira/governance.py` (`PrincipalRegistry`) | `/api/governance/principals`, IPC | Admin enrollment / rotation / revocation | SQLite WAL (`governance.db`) | `mira-daemon`, `mira-mcp-gateway` |
| Task Manifests & Delegation | `mira/proxy/agent_auth.py` + `mira/governance.py` | `/api/agents`, `/api/governance/tasks` | Admin / signed manifest issuer | SQLite WAL (`agent_auth.db`, `governance.db`) | `mira-proxy`, `mira-mcp-gateway` |
| Resource Budget Ledger | `mira/governance.py` (`DurableBudgetLedger`) | `/api/governance/budgets` | Atomic `reserve` / `commit` / `release` | SQLite WAL (`governance.db`, `BEGIN IMMEDIATE`) | `mira-mcp-gateway`, `mira-proxy` |
| Human Approvals | `mira/governance.py` (`ApprovalStore`) | `/api/governance/approvals` | `approve_once` / `deny` / `revoke` | SQLite WAL (`governance.db`) | `mira-desktop` Approval Inbox, `mira-mcp-gateway` |
| Tool Trust Passports | `mira/governance.py` + `mira/knowledge/` | `/api/governance/tool-passports` | Reviewed evidence ingestion only | `knowledge.db` | `mira-mcp-gateway`, `mira-mcp-server` |
| Verified Knowledge & Trust | `mira/retrieval.py`, `mira/ai/trust.py` | `/api/knowledge/*`, `/api/trust` | Signed knowledge packs / reviewed feedback | SQLite WAL (`knowledge.db`) | Desktop, Browser Companion, MCP, Proxy |
