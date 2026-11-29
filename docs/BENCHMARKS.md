# MIRA Benchmarks & Scientific Verification

All reproducible benchmark runners live in `benchmarks/` and output machine-readable JSON + Markdown reports in `reports/`:
- **v0.1 Live MVP, Qwen & Retrieval:** `benchmarks/qualify_qwen.py`, `benchmarks/qualify_retrieval.py`, `docker/qualify_live.py` (`12/12`).
- **Phase 6A Software Intelligence:** `docker/qualify_6a.py` (`7/7`).
- **Phase 6B Temporal & Adaptive Retrieval:** `docker/qualify_6b.py` (`5/5`).
- **Phase 7 Agent Security & Concurrency:** `benchmarks/run_phase7_eval.py` (`15/15`, `0` overspends across 20 threads), `docker/qualify_7.py` (`8/8`).
- **Phase 8 Continual Adaptation & 100k Scale:** `benchmarks/run_phase8_eval.py` (`100k` records in `460.9 ms`), `docker/qualify_8.py` (`6/6`).
- **Phase 8.5 Scientific Audit & Consolidation:** `reports/PHASE9_SCIENTIFIC_AUDIT.md` (explicitly separating deterministic policy ablations from real-model evaluations).
- **Phase 9 Enterprise Scale & Pilot:** `benchmarks/run_phase9_eval.py` (`100` simulated endpoints in `53.67 ms`, `1,065.9 MiB` total 5-container Docker stack), `docker/qualify_9.py` (`5/5`).
- **Phase 10 Real-Model Verification:** `benchmarks/run_phase10_eval.py` (`reports/PHASE10_BENCHMARK_VERIFICATION.md`).
