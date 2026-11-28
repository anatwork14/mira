# Milestone E — Security, Knowledge, Trust & Performance Benchmark (E04 / E05 / E07)

## 1. Operational Knowledge Database (`E04`)
Inspected live SQLite `knowledge.db` initialized via `bootstrap_operational_knowledge()` with ONNX E5 (`multilingual-e5-small@614241f622f53c4eeff9890bdc4f31cfecc418b3`, `onnx_fp32`):
- **Knowledge Revision:** `167` (monotonic ingestion transaction counter, not a raw entity count)
- **Entity Count:** `306`
- **Relationship Count:** `137`
- **Active Evidence Records:** `167` (`0` revoked)
  - `mira-authored-identity-metadata`: `123`
  - `mira-reviewed-defensive-guidance`: `32` (EN + VI)
  - `mira-synthetic-v1`: `5`
  - `reviewed-bootstrap`: `7`
- **Embedding Coverage:** `37 / 167` (`5` synthetic + `32` guidance cards embedded with 384-d E5 vectors; `130` software catalog entries use exact-key/graph lookup)
- **Database Size:** `327,680` bytes (`320 KB`)
- **Decision Wiring:** `/api/lab/assess` now invokes `query_hybrid_trust_evidence(..., mode="hybrid_graph")` and returns `evidence_ids`, `evidence_sources`, `decision_basis` (`verified_evidence` | `uncertain_evidence` | `policy_only`), `retrieval_mode`, and `knowledge_revision`.

## 2. Unified End-to-End Trust Validation (`E05`)
Executed `scripts/qualify_milestone_e_trust_bench.py` against packaged `MIRA.app` sidecars (`docker_running_containers = 0`, `PATH=/usr/bin:/bin`):
- **10-Category Evaluation Confusion Matrix:** `TP=2`, `FP=0`, `TN=7`, `FN=1`
  - **False Positive Rate (FPR):** `0.0000`
  - **False Negative Rate (FNR):** `0.3333` (`evil-phish.local` allowed by `/api/lab/assess` when `denylist_hosts` is empty and no domain-level `TrustProfile` threat record exists — documented honestly)
  - **Precision:** `1.0000`
  - **Recall:** `0.6667`
  - **Evidence-Assisted Cases:** `10 / 10` returned `evidence_ids` and `evidence_sources`
- **Live Proxy Upstream Transmission & Secret Leak Check:**
  - `native_proxy_blocked_hits = 0` (clarification: this counter measures **upstream target server hits** from blocked requests — `0` means **zero** blocked requests reached upstream)
  - Prohibited secret upload (`AKIA1234567890ABCDEF`): HTTP `403` before upstream (`unauthorized_upstream_transmissions = 0`)
  - Sensitive info leakage in decision outputs/logs: `0`

## 3. Performance & Resource Benchmark (`E07`)
- **Cold Runtime Startup (`E5 + Qwen + Core`):** `4465.8 ms` (`4.47 s`)
- **End-to-End Decision Latency (knowledge-assisted `/api/lab/assess` + 24 concurrent requests):**
  - `p50`: `40.52 ms`
  - `p95`: `43.00 ms`
  - `p99`: `44.41 ms`
  - **24 Concurrent Requests (8 workers):** `131.7 ms` total
- **LLM-Assisted Latency (`llama-server` Qwen3.5-0.8B Metal):** `345.0 ms` (separate from fast/knowledge paths)
- **Peak Process RSS:** `mira-embedding-sidecar: 581.1 MB`, `llama-server: 764.8 MB`, `mira-core-sidecar: 85.9 MB`, `mira-proxy-sidecar: 105.9 MB`
