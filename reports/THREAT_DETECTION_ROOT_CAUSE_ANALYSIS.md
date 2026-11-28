# F01 — Threat Detection Root-Cause Analysis

## 1. Incident Summary
During Milestone E (`E05`) evaluation, the synthetic phishing case `https://evil-phish.local/login` (`POST user=alice`) was expected to be `DENY` or `WARN`, but `/api/lab/assess` returned `ALLOW` (`reason_codes: ["ALLOW_DETERMINISTIC_CLEAN"]`, `decision_basis: "policy_only"` / `"uncertain_evidence"`), yielding `FN = 1` (`Recall = 0.6667`, `FNR = 0.3333`).

## 2. Pipeline Trace
Tracing `Input -> Interception -> Policy -> Retrieval -> Reasoning -> Trust Assessment -> Decision`:
1. **Input / Canonicalization:** `canonicalize_url("https://evil-phish.local/login")` correctly extracted `canonical_host = "evil-phish.local"` and `exact_keys = ["domain:evil-phish.local", "url:https://evil-phish.local/login"]`.
2. **Policy Configuration:** `/api/lab/assess` instantiated `PolicyEngine(PolicyConfig())` with `denylisted_hosts = set()` (empty).
3. **Knowledge Retrieval:** `bootstrap_operational_knowledge()` populated `167` records (`5` synthetic pattern fixtures + `130` approved software catalog entries + `32` EN/VI guidance cards), containing **zero domain/URL threat indicators**.
4. **Trust Applicability:** `query_hybrid_trust_evidence()` returned semantic guidance hits (`synthetic-phishing`, `catalog:guidance:phishing:en`) whose `exact_keys` did not match `domain:evil-phish.local`. Under `host_matched = False`, `compute_trust()` returned `TrustStatus.UNKNOWN` (never `OVERRIDDEN_MALICIOUS`).
5. **Contextual Risk Assessment:** `PolicyEngine.evaluate()` lacked a deterministic unknown-destination contextual risk assessment for `POST` requests to unknown domains exhibiting phishing/lookalike signals (`evil-phish.local/login`).
6. **Routing / Model Invocation:** Neither Adaptive GraphRAG escalation nor Qwen3.5-0.8B reasoning was triggered for unknown-destination risk.

## 3. Root Causes Identified
1. **Missing Threat Intelligence Indicators:** Operational knowledge had no threat-indicator ingestion pipeline for URL/domain/CVE/OSV feeds (`F02/F03`).
2. **No Unknown-Destination Contextual Risk Layer:** Unknown hosts without explicit denylist entries defaulted straight to `ALLOW_DETERMINISTIC_CLEAN` even on `POST /login` to suspicious hostnames (`F05`).
3. **Disconnected Evidence & Policy Path:** Only `/api/lab/assess` was updated in Milestone E, whereas Browser Companion, Native Proxy, and MCP Gateway must share the same canonical threat-intelligence and applicability pipeline (`F06`).

## 4. Remediation Plan (Milestone E.1)
- Do **not** hardcode `evil-phish.local` into a static denylist.
- Implement `mira/knowledge/threat_feed.py` (`F03/F04`) for schema-validated, source-attributed threat indicator ingestion with strict applicability boundaries (no parent-domain or shared-hosting inheritance).
- Add deterministic unknown-destination contextual risk assessment (`F05`) in `mira/policy/engine.py` (`ALLOW` for benign unknown `GET`, `WARN`/`HOLD` for suspicious contextual combinations).
- Wire cross-surface consumption across Core, Proxy, Browser DNR, and MCP (`F06`), and validate on a `500+` case held-out benchmark + `B0–B8` ablation (`F07/F08`).
