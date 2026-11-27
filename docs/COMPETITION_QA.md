# MIRA Competition Technical Q&A (F06)

**Q1: Why not use a frontier cloud LLM for security classification?**  
Sending raw corporate traffic, cookies, and internal URLs to external APIs violates local-first privacy and adds network latency. MIRA runs `Qwen3.5-0.8B` (~938 MiB) + `multilingual-e5-small` locally in ~1.04 GiB total stack RAM.

**Q2: What stops prompt injection from tricking Qwen into allowing a malicious request?**  
`SecurityAssessment` and `IntentAssessment` (`advisory_only=True`) can **never** grant permissions, widen a `TaskManifest`, or weaken a deterministic `DENY`/`WARN`. Deterministic rules, signed manifests, atomic budgets, and IFC remain authoritative.

**Q3: How does MIRA adapt to new threats without retraining Qwen?**  
Through Ed25519-signed K02 Knowledge Packs, incremental SQLite updates, reverse-indexed `TrustReassessmentEngine`, and `ContinuousExposureAnalyzer`. Updating evidence updates enforcement and trust without modifying model weights.

**Q4: How do you prevent AI agents from overspending or escalating privileges?**  
Agents authenticate with request-bound HMAC-SHA256 + replay nonces, execute under signed `TaskManifest`s with strict delegation attenuation, and reserve `ResourceBudget`s atomically via SQLite `BEGIN IMMEDIATE` transactions (`0` overspends across 20 concurrent threads).

**Q5: What are the honest limitations today?**  
QUIC/HTTP3 and pinned TLS are unsupported (explicitly reported); local OS execution blocking requires MDM/EDR integration; native Linux/Windows personal proxy modes and live corporate OIDC IdP integration are post-beta roadmap items.
