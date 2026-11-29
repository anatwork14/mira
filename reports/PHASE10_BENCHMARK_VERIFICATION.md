# Phase 10 benchmark verification

Measured component results; no SOTA claims.

- 1_security: OFFLINE; n=12
- 2_retrieval: MEASURED; n=see per-mode query denominators
- 3_temporal: MEASURED; n=3
- 4_adaptation: MEASURED; n=4
- 5_agent: MEASURED; n=result.total_scenarios; includes non-classification invariants and fallback IntentAssessor
- 6_enterprise: MEASURED; n=result keys identify simulated endpoint counts; latency measured per operation

## 1_security

Rows = reference; columns = prediction. UNKNOWN remains abstention.

| Reference | SUSPICIOUS | BENIGN | UNKNOWN |
|---|---:|---:|---:|
| SUSPICIOUS | 0 | 0 | 10 |
| BENIGN | 0 | 0 | 2 |
| UNKNOWN | 0 | 0 | 0 |
n=12; positive denominator=10; negative denominator=2; recall=0.0; FPR=0.0; abstentions=12.

## Retrieval rankings

| Mode | Queries | Recall@3 | Precision@3 | MRR@3 | nDCG@3 |
|---|---:|---:|---:|---:|---:|
| R0 | 20 | 0.1667 | 0.1667 | 0.5000 | 0.3726 |
| R1 | 20 | 0.2083 | 0.1667 | 0.3333 | 0.2727 |
| R2 | 20 | 0.5167 | 0.4167 | 0.7000 | 0.5214 |
| R3 | 20 | 0.6583 | 0.5333 | 0.8833 | 0.7647 |
| R4 | 20 | 0.5000 | 0.5000 | 0.5000 | 0.5000 |
| R5 | 20 | 0.6583 | 0.5333 | 0.8833 | 0.7647 |
| R5_no_edges | 20 | 0.6583 | 0.5333 | 0.8833 | 0.7647 |

## 3_temporal

Rows = reference; columns = prediction. UNKNOWN remains abstention.

| Reference | SUSPICIOUS | BENIGN | UNKNOWN |
|---|---:|---:|---:|
| SUSPICIOUS | 1 | 0 | 0 |
| BENIGN | 0 | 2 | 0 |
| UNKNOWN | 0 | 0 | 0 |
n=3; positive denominator=1; negative denominator=2; recall=1.0; FPR=0.0; abstentions=0.

Agent invariant checks: 15/15; heuristic IntentAssessor, no Qwen call.

## Simulated enterprise operations

| Endpoints | Total ms | p95 ms |
|---|---:|---:|
| 1 | 1.15 | 1.143 |
| 5 | 3.17 | 0.758 |
| 20 | 11.73 | 0.681 |
| 100 | 56.69 | 0.584 |

## Runtime availability

{
  "e5": {
    "status": "MEASURED",
    "model_id": "multilingual-e5-small@local-unverified-revision",
    "load_ms": 3821.8474593013525,
    "path": "/Users/teobun/Desktop/workspace/projects/mira/models/multilingual-e5-small",
    "weight_sha256": "1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477",
    "dimension": 384
  },
  "qwen": {
    "status": "OFFLINE",
    "error_type": "RuntimeError",
    "detail": "Qwen probe explicitly skipped; availability not established"
  }
}

## Limitations

- Synthetic small component fixtures; labels pending independent review.
- No held-out production dataset, confidence intervals, or SOTA claim.
- Temporal/adaptation/agent/enterprise runs are deterministic components, not Qwen ablations.
- Simulated endpoints do not establish distributed fleet throughput.
- Local model hashes identify files; upstream revision is unverified unless supplied.
- Qwen is not qualified when --skip-qwen or --offline is set; host qualification remains pending.

Confusion matrices, abstentions, EN/VI breakdowns, denominators, raw per-case results and provenance are in phase10_eval_metrics.json.
