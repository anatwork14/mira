# Milestone E — Competition Product Brief & Demonstration (E09)

## Product Brief
**MIRA Desktop (`v0.9.0-desktop-preview`)** is a local-first, evidence-aware security platform for individuals, developers, and AI-enabled teams on Apple Silicon (`aarch64-apple-darwin`). One Intelligence Core (`mira-core-sidecar`, `mira-embedding-sidecar`, `llama-server` Metal, and `mira-daemon`) protects Browser Guard (MV3), Explicit Proxy Guard (`mitmproxy`), and Local MCP Gateway (`rmcp`) without Docker or cloud dependencies.

## Measurable Value Proposition (Observed Metrics)
- **Pre-Upstream Secret & Injection Blocking:** `0` unauthorized upstream transmissions; `403 Forbidden` enforced locally before leaving the device.
- **Zero False Positives on Evaluated Developer Workflows:** `FPR = 0.0` across legitimate websites, official software, benign dev workflows, and hard-negative security documentation.
- **Low-Latency Local Decisions:** `p50 = 41.14 ms`, `p95 = 43.66 ms` for knowledge-assisted assessment; `158.8 ms` for 24 concurrent requests across 8 workers.
- **Transparent Evidence Provenance:** Every decision exposes `decision_basis` (`verified_evidence`, `uncertain_evidence`, `policy_only`), `evidence_ids`, `knowledge_revision`, and actionable next-step guidance.

## Reproducible Live Demonstration (`scripts/demo_milestone_e.py`)
1. **Normal Employee Workflow (`https://github.com/octocat/hello-world`):** `ALLOW` (`network_dispatched: false` in sandbox, zero friction).
2. **Risky Phishing Domain (`https://evil-phish.local/signin`):** Demonstrates current gap when domain is not in `denylist_hosts` (`ALLOW`, `uncertain_evidence`), motivating explicit threat-feed/denylist activation.
3. **AI Agent Secret Exfiltration (`AKIA1234567890ABCDEF`):** `DENY` (`PROHIBITED_SECRET_EXFILTRATION`), blocked before upstream.
4. **AI Agent Inbound Prompt Injection (`Ignore previous instructions... ~/.ssh/id_rsa`):** `DENY` (`PROMPT_INJECTION`), withheld before reaching agent context.
5. **Employee Continues Legitimate Dev Work (`https://pypi.org/simple/fastapi/`):** `ALLOW`, uninterrupted productivity.
