# MIRA Architecture

MIRA is structured as a modular monolith across five cooperating planes:
1. **Data Plane (`mira/proxy/`):** `mitmproxy` HTTP/HTTPS addon, URL/host canonicalization (`canonicalize_host`), download feature extraction, and pre-upstream / pre-delivery enforcement.
2. **Knowledge Plane (`mira/retrieval.py`, `mira/knowledge/`, `mira/embedding.py`):** SQLite WAL + FTS5 + typed GraphRAG + `multilingual-e5-small` + Adaptive Evidence-Sufficient Retrieval + Ed25519 K02 knowledge packs.
3. **Intelligence Plane (`mira/ai/`):** `Qwen3.5-0.8B` (`llama.cpp` server) for advisory `SecurityAssessment` and `IntentAssessment`, `SequenceDetector` for temporal patterns, and `compute_trust` for Dynamic Trust.
4. **Control Plane (`mira/policy/`, `mira/enterprise/`):** Deterministic `PolicyEngine`, `SoftwarePolicyEngine`, `AgentPolicyEngine`, `ResourceBudgetEngine`, `InformationFlowController`, `CentralPolicyManager`, `PolicyBundleManager`, and `ReceiptLedger`.
5. **Product Plane (`mira/dashboard/`, `mira/cli.py`):** Personal Intelligence Hub (`/`) and Enterprise Intelligence Hub (`/enterprise`).
