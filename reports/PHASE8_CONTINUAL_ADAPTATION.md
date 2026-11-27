# MIRA Phase 8 — Continual Adaptation Benchmark (K12)

**Runner:** `benchmarks/run_phase8_eval.py`  
**Metrics Artifact:** `reports/phase8_eval_metrics.json`

## Ablation Results (12 Chronological Adaptation Scenarios, Model Weights Frozen)

| Configuration | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| `B0_policy_only` | 0.0000 | 0.0000 | 0.0000 | 0.2500 |
| `B1_static_knowledge` | 0.0000 | 0.0000 | 0.0000 | 0.2500 |
| `B2_updated_exact` | 1.0000 | 0.4444 | 0.6154 | 0.5833 |
| `B3_updated_hybrid` | 1.0000 | 0.6667 | 0.8000 | 0.7500 |
| `B4_updated_graphrag` | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `B5_full_mira` | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

## Adaptation Latencies

- **Source-to-Index (`KnowledgePack` Ed25519 verify + load):** `15.6 ms`
- **Index-to-Trust (`TrustReassessmentEngine.upsert`):** `2.952 ms`
- **Foundation Models:** `Qwen3.5-0.8B` and `multilingual-e5-small` weights remained completely frozen throughout.
