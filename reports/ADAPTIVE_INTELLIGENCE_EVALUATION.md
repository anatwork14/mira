# Adaptive Intelligence Evaluation (C08, C09, C20)

**Module:** `mira/adaptive_runtime.py` (`run_l0_to_l4_pipeline`, `evaluate_evidence_sufficiency`)

## C20 Policy-Aware Pipeline Benchmark (`n=40` actions per profile)

| Profile | p50 (ms) | p95 (ms) | Early-Exit Rate | E5 Invocations | Qwen Invocations |
| --- | --- | --- | --- | --- | --- |
| `lite` | `0.001` | `0.003` | `0.50` | `0` | `0` |
| `adaptive` | `0.001` | `0.003` | `0.50` | `20` | `10` |
| `balanced` | `0.001` | `0.002` | `0.50` | `20` | `10` |

- `L0_MANDATORY_PROHIBITION` terminates immediately before retrieval or LLM inference.
- Deterministic sufficiency predicates (`browser_navigation`, `software_download`, `mcp_tool_invocation`) record `required_evidence`, `available_evidence`, `missing_evidence`, and `sufficiency_result` explicitly.
