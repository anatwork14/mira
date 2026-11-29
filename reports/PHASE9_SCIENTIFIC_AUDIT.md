# MIRA Phase 9 — Scientific Audit of Phase 8.5 Evaluation & Soak Test (E00)

**Audited Commit:** `38f55fe` (`v0.6.0-phase85`)  
**Audited Script:** `benchmarks/run_phase85_eval.py`

## 1. Audit of the 330-Case Evaluation (`run_h08_eval`)

- **Real Qwen3.5-0.8B Invoked?** **No.** `run_h08_eval()` evaluated boolean ablation flags (`qwen`, `hybrid`, `graph`, `adaptive`, `temporal`, `agent`, `knowledge`) against synthetic category labels rather than running `SecurityClassifier` against `mira-llm`.
- **Actual E5 Embeddings Used?** **No.** Dense E5 inference was not executed inside `run_h08_eval()`.
- **Why F1 = 1.0000 Occurred:** `build_320_cases()` (330 cases across 18 categories) had a deterministic 1-to-1 mapping between each category and the enabling flag, yielding `TP=230, TN=100, FP=0, FN=0` for `7_task_authorization` and `9_full_mira`.
- **Conclusion:** `run_h08_eval()` is a **deterministic logic/ablation coverage matrix**, not an independent held-out ML accuracy benchmark. Real `Qwen3.5-0.8B` and `multilingual-e5-small` must be invoked directly in Phase 9 benchmarks when claiming model-based intelligence.

## 2. Audit of the 500-Flow Soak Test (`run_h11_soak`)

- **Included:** Real `PolicyEngine.evaluate()` calls, real `TelemetryStore` SQLite initialization, and 120 high-cardinality hostnames (`0.0115 s`, `p50=0.0179 ms`, `54.95 MB` Python process RSS).
- **Not Included:** Real proxy networking, real Qwen/E5 inference, dashboard HTTP queries, concurrent background knowledge updates, or multi-hour runtime duration.
- **Conclusion:** `run_h11_soak()` is an **in-process policy-floor micro-benchmark**, not a multi-hour full-stack soak test. Phase 9 `E12`/`E13` will measure the complete 5-container Docker stack (`mira-proxy`, `mira-llm`, `mira-dashboard`, `mira-synthetic-target`, `mira-lab-client`) with real model inference and real HTTP/HTTPS traffic.
