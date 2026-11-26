# MIRA Architecture & Engineering Decisions

## ADR-001: Proxy-first 48h Scope as Active MVP
- **Decision:** Adopt `docs/PROXY_FIRST_48H.md` as the active MVP architecture; defer Temporal Observation Graph (Phase 6) to post-MVP.
- **Rationale:** Establishes a real bidirectional HTTP(S) enforcement boundary first while keeping the two-day sprint achievable.

## ADR-002: Frozen Shared Contracts (`mira/contracts.py`)
- **Decision:** Freeze Pydantic v2 schemas in `mira/contracts.py` before parallel worktree development begins.
- **Rationale:** Enables Neon (proxy/policy/storage), Sol (AI/GraphRAG/trust), Hydrogen (dashboard/integration), and Haiku (eval/validation) to develop concurrently without contract drift.

## ADR-003: `WARN` Must Hold/Block, Never Silently `ALLOW`
- **Decision:** `PolicyDecision.effective_blocks_flow()` returns `True` for both `DENY` and `WARN`.
- **Rationale:** Security invariant — ambiguous or held flows must not pass upstream or downstream unapproved.

## ADR-004: License Preservation
- **Decision:** Keep existing `LICENSE` (MIT) untouched until repository owner explicitly approves any change to Apache-2.0.
- **Rationale:** Governance rule — never alter licensing without maintainer authorization.
