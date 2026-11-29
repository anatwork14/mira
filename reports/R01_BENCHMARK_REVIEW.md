# R01 — Independent Benchmark Review (`540`-Case Held-Out Suite)

## 1. Suite Composition & Separation
Evaluated in `scripts/qualify_milestone_e1_benchmarks.py` (`540` total cases = `15` categories × `36` cases each):
- **Known-Indicator Positives (`108` cases):** `known_phishing` (`36`), `vulnerable_version` (`36`), `revoked_auth` (`36`) — matched against `ThreatFeedIngestor` records.
- **Unseen Contextual / Policy Positives (`216` cases):** `unseen_suspicious` (`36`, punycode + lookalike + `POST /login` + `password=`), `software_impersonation` (`36`), `sensitive_transfer` (`36`), `prompt_injection` (`36`), `mcp_unauthorized` (`36`), `mcp_schema_modified` (`36`) — **zero overlap** with `ThreatFeedIngestor` indicators.
- **Negatives / Benign (`216` cases):** `legitimate_new` (`36`), `shared_hosting` (`36`, `*.github.io`), `legitimate_software` (`36`), `mcp_authorized` (`36`), `benign_hard_negative` (`36`), `unknown_outcome_benign` (`36`).

## 2. Why `B1–B7` Achieve Identical Accuracy (`Recall = 1.0`, `F1 = 1.0`)
- **`B0` (Policy Only):** `TP=252, FP=0, TN=216, FN=72` (`Recall=0.7778, F1=0.875, Hold Rate=0.2000`). `B0` catches `sensitive_transfer`, `prompt_injection`, `mcp_unauthorized`, `mcp_schema_modified`, `unseen_suspicious`, `software_impersonation`, and `known_phishing` (via hostname token `phish` + `POST /login`), but misses `vulnerable_version` (`36`) and `revoked_auth` (`36`) because it has no threat intelligence lookup.
- **`B1–B7` (Intel-Enabled):** All `3` known-threat categories were ingested with exact `domain:` keys matching the evaluated hosts. Consequently, `B1` (exact lookup) already resolves 100% of them (`FN: 72 -> 0`, `Hold Rate: 0.2000 -> 0.1333`).
- **Explicit Limitation:** This `540`-case benchmark **does not** demonstrate GraphRAG (`B6`) accuracy superiority over `B1` exact retrieval; the value of `B7` (adaptive evidence-sufficient retrieval) in this benchmark is **efficiency** (`e5_invocation_rate = 0.0` vs `1.0` in `B5/B6`).
- **HOLD Semantics & Detection vs Prevention:** `HOLD` (`WARN`, `requires_hold=True`, `13.33%` of cases) blocks unapproved continuation without claiming certainty. All `540` cases are controlled synthetic evaluations and do **not** prove perfect real-world security.
