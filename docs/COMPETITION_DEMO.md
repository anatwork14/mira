# MIRA Competition Presentation & Demonstration Package (F06)

## 1. 60-Second Elevator Pitch
MIRA (**Measurable Intelligence for Risk & Assurance**) is a local-first, adaptive security proxy for humans, software downloads, and AI agents. Unlike static blocklists or cloud AI gateways that leak private traffic, MIRA runs locally in ~1 GiB of RAM using `Qwen3.5-0.8B`, `multilingual-e5-small`, and an SQLite Hybrid GraphRAG engine. Deterministic rules and signed policies enforce hard boundaries first; Adaptive Retrieval fetches verified evidence; and `Qwen3.5-0.8B` provides strictly advisory risk and intent assessment that can never grant permissions or weaken a `DENY`/`WARN`.

## 2. Three-Minute Business Presentation
- **Problem:** Organizations face shadow AI usage, vulnerable software downloads, prompt-injection-to-exfiltration chains, and over-privileged AI agents — while cloud security proxies create privacy and latency costs.
- **Target Users:** Security-conscious developers (Personal Hub), IT/Security teams running controlled pilots (Enterprise Hub), and AI agent operators needing bounded execution.
- **Solution:** One modular local-first proxy combining deterministic enforcement, domain-software-CVE intelligence, temporal sequence detection, agent task manifests & atomic budgets, and Ed25519-signed policy bundles + verifiable receipts.
- **Business Value:** Zero external AI API cost, full local privacy, auditable receipts, and continuous adaptation via signed knowledge packs without retraining the foundation model.

## 3. Five-Minute Technical Walkthrough
1. **Data Plane:** `mitmproxy` enforces pre-upstream request blocking (`403`/`423`) and pre-delivery response withholding.
2. **Knowledge Plane:** SQLite WAL + FTS5 + typed GraphRAG + `multilingual-e5-small` (`130` software products across `13` categories, `32` EN/VI guidance cards, guidance-only embeddings).
3. **Intelligence Plane:** `Qwen3.5-0.8B` (`llama.cpp`) invoked only on Smart Path (`advisory_only=True`).
4. **Control & Enterprise Plane:** `AgentPolicyEngine` (HMAC auth, replay cache, `BEGIN IMMEDIATE` budgets, `DataClass` IFC), `TenantIsolationManager`, `EnterpriseAuthRBAC` (9 roles), `PolicyBundleManager`, and `ReceiptLedger`.

## 4. Live & Offline Fallback Demonstration
- **Live 5-Container Stack:** `docker compose -f docker/docker-compose.yml up -d` + `PYTHONPATH=. .venv/bin/python docker/qualify_live.py` + `docker/qualify_9.py` + `http://127.0.0.1:8088/` & `/enterprise`.
- **Offline Fallback Demo:** `PYTHONPATH=. .venv/bin/python scripts/run_flagship_demo.py` (5 deterministic scenarios).

## 5. Honest Scope & Limitations
Explicit HTTP/HTTPS only (QUIC/HTTP3 and pinned TLS are reported `UNSUPPORTED`); proxy download blocking does not replace OS-level MDM/EDR binary execution control; internal reviews are engineering audits rather than external certifications.
