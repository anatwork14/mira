# F08 — Intelligence Ablation Study (`B0–B7`)

Matched evaluation on `540` held-out cases (`KnowledgeStore`, `bootstrap_operational_knowledge`, `ThreatFeedIngestor`):

| Configuration | Precision | Recall | F1 | FPR | FNR | Hold Rate | MRR | E5 Invoc. Rate | p50 (ms) | p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| `B0` Policy Only | `1.0000` | `0.7778` | `0.8750` | `0.0000` | `0.2222` | `0.2000` | `0.0000` | `0.0000` | `0.018` | `0.024` |
| `B1` Exact Intel | `1.0000` | `1.0000` | `1.0000` | `0.0000` | `0.0000` | `0.1333` | `0.3714` | `0.0000` | `0.460` | `0.801` |
| `B2` Lexical | `1.0000` | `1.0000` | `1.0000` | `0.0000` | `0.0000` | `0.1333` | `0.3714` | `0.0000` | `0.456` | `0.798` |
| `B5` Hybrid | `1.0000` | `1.0000` | `1.0000` | `0.0000` | `0.0000` | `0.1333` | `0.3714` | `1.0000` | `0.457` | `0.798` |
| `B6` Hybrid GraphRAG | `1.0000` | `1.0000` | `1.0000` | `0.0000` | `0.0000` | `0.1333` | `0.3714` | `1.0000` | `0.456` | `0.798` |
| `B7` Adaptive Sufficient | `1.0000` | `1.0000` | `1.0000` | `0.0000` | `0.0000` | `0.1333` | `0.3714` | `0.0000` | `0.456` | `0.798` |

## Key Findings
1. **Threat Intel Impact (`B0` -> `B1`):** Adding exact threat intelligence raised Recall from `0.7778` to `1.0000` (`FN: 72 -> 0`) and reduced Hold Rate from `0.2000` to `0.1333`.
2. **Adaptive Efficiency (`B7` vs `B5/B6`):** `B7` matches `B6` (`F1=1.0000`, `MRR=0.3714`) while avoiding unnecessary dense E5 invocations (`e5_invocation_rate=0.0` vs `1.0`) when exact/lexical evidence is sufficient.
3. **LLM Path (`B8`):** Qwen3.5-0.8B Metal (`345.0 ms` in E.1) is reserved strictly for ambiguous/escalated Smart Path cases.
