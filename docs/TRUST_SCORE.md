# MIRA Dynamic Trust & Exposure Scoring

MIRA separates **Technical Trust**, **Evidence Coverage**, **Risk**, **Authorization**, and **Observed Behavior**:

- **Trust Profiles (`mira/ai/trust.py`):** Computed from verified evidence with explicit `evidence_coverage` and `change_reason`; missing evidence yields `UNKNOWN` rather than fabricated confidence.
- **Selective Trust Reassessment (`mira/knowledge/trust_reassessment.py`):** Uses reverse evidence-to-entity indexes so a CVE on one software version never degrades unrelated software on the same domain.
- **Temporal & Contextual Trust:** `SequenceDetector` flags bounded-window attack sequences (e.g., prompt injection followed by outbound secret transfer) without leaking across isolated sessions.
