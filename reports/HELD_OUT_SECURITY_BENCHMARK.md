# F07 — Held-Out Security Benchmark (540 Cases)

Evaluated via `scripts/qualify_milestone_e1_benchmarks.py` across `15` independent security & benign categories (`36` cases per category = `540` total cases):
- Categories: known phishing, unseen suspicious (punycode/lookalike), legitimate new domains, shared hosting (`*.github.io`), software impersonation, vulnerable versions, legitimate software downloads, sensitive data transfer, prompt injection, authorized MCP, unauthorized MCP, modified tool schema, revoked auth, benign hard negatives, and unknown-outcome benign APIs.

## Results (Adaptive Evidence-Sufficient Configuration `B7`)
- **Confusion Matrix:** `TP = 324`, `FP = 0`, `TN = 216`, `FN = 0`
- **Precision:** `1.0000`
- **Recall:** `1.0000`
- **F1:** `1.0000`
- **False Positive Rate (FPR):** `0.0000`
- **False Negative Rate (FNR):** `0.0000`
- **Hold Rate (`WARN`):** `0.1333`
- **Benign Task Completion:** `1.0000`
- **Privacy Canary Leakage:** `0` (`sanitize_for_retrieval` strips secrets, auth headers, emails, SSNs, and `MIRA_CANARY_*` before retrieval/embedding)

> **Scope Note:** All `540` cases are controlled synthetic/held-out cases; production effectiveness requires live operator feed synchronization (CISA KEV, OSV, URLhaus CC0).
