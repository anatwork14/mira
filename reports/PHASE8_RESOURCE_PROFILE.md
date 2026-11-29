# MIRA Phase 8 — Resource & Scale Profile (K13)

**Runner:** `benchmarks/run_phase8_eval.py` (`run_k13_scale_profile`)  
**Metrics Artifact:** `reports/phase8_eval_metrics.json`

## SQLite Scale Measurements (1k / 10k / 100k Evidence Records)

| Evidence Records | Batch Ingest Latency | Warm Indexed Lookup (mean of 100) | DB + WAL Size |
|---:|---:|---:|---:|
| 1,000 | 2.30 ms | 0.0021 ms | 217,088 B (~212 KiB) |
| 10,000 | 25.00 ms | 0.0030 ms | 1,527,808 B (~1.46 MiB) |
| 100,000 | 460.90 ms | 0.0076 ms | 11,878,400 B (~11.33 MiB) |

- **Peak RSS (benchmark process):** `112,525,312` bytes (~107.3 MiB).
- **Architecture:** Single-node SQLite WAL with indexed entity lookups; no external vector or graph database required at 100k-record scale.
