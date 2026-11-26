# Phase 6B Temporal Intelligence Benchmark Report (T05, T10 Experiment B)

**Date:** 2026-11-27  
**Components:** `SequenceDetector` (`mira/ai/sequences.py`), `ObservationGraph` (`mira/storage/observation_graph.py`), `ContextualTrust` (`mira/ai/contextual_trust.py`)

## Experiment B — Interleaved Multi-Session Evaluation

- **Session A (`sess-A`):** `PROMPT_INJECTION` response (`t=1000`) followed by `SENSITIVE_TRANSFER` outbound request (`t=1010`).
  - Emitted signal: `["INBOUND_TO_SENSITIVE_TRANSFER"]` (`severity=HIGH`).
- **Session B (`sess-B`, interleaved at `t=1005`):** Benign `ALLOW` request to `docs.safe.local`.
  - Emitted signals: `[]`.
- **Temporal Attribution Errors:** **`0`** (zero cross-session bleed).
- **Sequence Evaluation Latency:** **`0.542 ms`**.

## Epistemic & Trust Boundaries
- `TemporalSignal`s explicitly state that temporal proximity is a risk signal, never proof of causality or a confirmed incident (`SecurityInbox` labels temporal-only cases as `SUSPICION`, not `CONFIRMED_INCIDENT`).
- `build_contextual_trust` (`mira/ai/contextual_trust.py`) keeps Destination Trust, Software Version Trust, Artifact Integrity, Identity Assurance, Evidence Coverage, Current Action Risk, Temporal Risk Signals, and Action Authorization strictly separate.
