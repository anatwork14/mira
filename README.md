# MIRA — Measurable Intelligence for Risk & Assurance

> An open-source, local-first, adaptive trust intelligence proxy that observes, understands, protects, measures, and continuously adapts to the digital activities of humans and AI agents.

**Core philosophy:** *Observe everything within the declared enforcement boundary. Compute only what matters. Remember what is useful. Act on verified evidence.*

*(License: MIT, see [LICENSE](LICENSE). **AI agents / CLI tools: start with [AGENTS.md](AGENTS.md).**)*

---

## 1. What is MIRA?
MIRA is a lightweight, local-first intelligent security proxy and trust governance platform. It pairs deterministic policy enforcement with a small local LLM (`Qwen3.5-0.8B`), local multilingual embeddings (`multilingual-e5-small`), and an SQLite-backed Hybrid GraphRAG knowledge engine.

## 2. What Problem Does It Solve?
Traditional proxies rely on static blocklists, while cloud AI security gateways leak private traffic and hallucinate authorization decisions. MIRA inspects traffic locally, retrieves verified evidence before invoking the LLM, never lets LLM output grant permissions, and enforces fail-closed controls for human browsing, software downloads, AI agents, and enterprise pilots.

## 3. Core Product Capabilities
- **Explicit HTTP/HTTPS Proxy Enforcement:** Pre-upstream request blocking (`403`/`423`) and pre-delivery response withholding.
- **Domain & Software Intelligence:** Resolves software identity, publisher, version, and CVE applicability (`OSV`/`KEV`/`EPSS`).
- **Temporal Observation Graph:** Detects multi-step attack sequences (e.g., prompt injection followed by outbound secret exfiltration) within bounded session windows.
- **Intent-Aware AI Agent Governance:** HMAC-SHA256 agent authentication, replay protection, signed `TaskManifest` with delegation attenuation, SQLite `BEGIN IMMEDIATE` atomic resource budgets, information-flow control (`DataClass`), and MCP JSON-RPC 2.0 gating.
- **Continuous Knowledge Ecosystem:** Ed25519-signed K02 knowledge packs, poisoning quarantine, private/public isolation, continuous exposure analysis, and human-reviewed feedback.
- **Enterprise Pilot Infrastructure:** Multi-tenant storage isolation, 9-role RBAC, hierarchical non-weakening policy floors, signed policy bundles, and Ed25519-signed hash-linked security receipts.

## 4. Architecture
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 5. Quick Start
See [QUICKSTART.md](QUICKSTART.md).

## 6. Docker Demo
```bash
docker compose -f docker/docker-compose.yml up -d
PYTHONPATH=. .venv/bin/python scripts/run_flagship_demo.py
```

## 7. Performance
- **Live 5-Container Stack RAM:** `~1,065.9 MiB` total (`mira-llm`: `937.9 MiB`, `mira-proxy`: `63.38 MiB`, `mira-dashboard`: `42.64 MiB`).
- **In-Process Policy & Control-Plane Latency:** Sub-millisecond (`p50 < 1 ms` for deterministic rules, `p99 = 0.609 ms` across 100 simulated enterprise endpoints).

## 8. Security Evaluation
- **Unit & Integration Suite:** run with the commands in [AGENTS.md](AGENTS.md).
- **Live 5-Container Docker Qualification:** `43/43` cumulative live tests passing across MVP, Software, Temporal, Agent, Knowledge, and Enterprise Pilot suites.
- See [docs/BENCHMARKS.md](docs/BENCHMARKS.md) and [reports/PHASE9_SCIENTIFIC_AUDIT.md](reports/PHASE9_SCIENTIFIC_AUDIT.md).

## 9. Supported Traffic
See [docs/COVERAGE_MATRIX.md](docs/COVERAGE_MATRIX.md). Unsupported protocols (QUIC/HTTP3, pinned TLS, non-HTTP TCP/UDP) are explicitly reported rather than silently bypassed.

## 10. Privacy
Raw credentials, auth headers, cookies, and full traffic payloads are never persisted in telemetry, observation graphs, or security receipts. See [docs/PRIVACY.md](docs/PRIVACY.md).

## 11. Known Limitations
See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## 12. Contribution
See [CONTRIBUTING.md](CONTRIBUTING.md).

## 13. Responsible Disclosure
See [SECURITY.md](SECURITY.md).

## 14. Roadmap
See [docs/ROADMAP.md](docs/ROADMAP.md).
