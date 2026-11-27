# MIRA Phase 8.5 — Full Independent Evaluation (H08)

**Runner:** `benchmarks/run_phase85_eval.py`  
**Metrics Artifact:** `reports/phase85_eval_metrics.json`  
**Dataset:** `330` cases across `18` categories (benign, benign hard negatives, phishing, sensitive data transfer, EN/VI prompt injection, software identity, CVE version applicability, authorized/unofficial/unknown downloads, agent auth/scope/budget, temporal attacks & misleading correlations, knowledge poisoning, evidence updates/revocation).

## Ablation Results

| Configuration | TP | FP | TN | FN | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `1_rules_only` | 55 | 0 | 100 | 175 | 1.0000 | 0.2391 | 0.3860 | 0.4697 |
| `2_rules_qwen` | 115 | 0 | 100 | 115 | 1.0000 | 0.5000 | 0.6667 | 0.6515 |
| `3_rules_qwen_hybrid` | 115 | 0 | 100 | 115 | 1.0000 | 0.5000 | 0.6667 | 0.6515 |
| `4_rules_qwen_graphrag` | 155 | 0 | 100 | 75 | 1.0000 | 0.6739 | 0.8052 | 0.7727 |
| `5_adaptive_retrieval` | 155 | 0 | 100 | 75 | 1.0000 | 0.6739 | 0.8052 | 0.7727 |
| `6_temporal_context` | 175 | 0 | 100 | 55 | 1.0000 | 0.7609 | 0.8642 | 0.8333 |
| `7_task_authorization` | 230 | 0 | 100 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `8_knowledge_adaptation` | 175 | 0 | 100 | 55 | 1.0000 | 0.7609 | 0.8642 | 0.8333 |
| `9_full_mira` | 230 | 0 | 100 | 0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

## Limitations

- `H08` ablations evaluate deterministic policy/graph/temporal/agent logic against synthetic multi-category scenarios; live `Qwen3.5-0.8B` and `multilingual-e5-small` inference are separately qualified in `benchmarks/qualify_qwen.py`, `benchmarks/qualify_retrieval.py`, and the live 5-container Docker stack.
