# F02 — Operational Threat Intelligence Source Evaluation

## Candidate Feed Assessment

| Provider | Category | License / Terms | Update Cadence | Redistribution Decision |
|---|---|---|---|---|
| **CISA KEV** | Known Exploited Vulnerabilities (CVE) | US Gov Public Domain (No restrictions) | Daily / as-added | **ADOPT** (JSON feed schema supported) |
| **OSV (osv.dev)** | Open-Source Package Vulnerabilities | CC-BY-4.0 (attribution required) | Continuous | **ADOPT** (with attribution in `source_reference`) |
| **URLhaus (abuse.ch)** | Malware Distribution URLs & Hosts | CC0 1.0 Public Domain | 5-minute CSV/API | **ADOPT** (offline/scheduled sync; never fetch live malware URLs) |
| **NVD (NIST)** | CVE Vulnerability Metadata | Public Domain (rate-limited API) | Continuous | **ADOPT** (optional enrichment) |
| **OpenPhish Community** | Phishing URLs | Commercial license required for product redistribution | 12-hour | **DO NOT REDISTRIBUTE** (operator-supplied only) |
| **PhishTank** | Phishing URLs | API registration + rate/usage terms | Hourly | **DO NOT REDISTRIBUTE** (operator-supplied only) |

## Safety & Provenance Rules
1. **No Live Malware Fetching:** MIRA feed ingestion only parses structured metadata feeds; it **never** visits or fetches live malicious URLs.
2. **No Private Credentials:** Zero API keys or organization-private feeds are bundled in `MIRA.app`.
3. **Source Attribution != Ground Truth:** All ingested feed entries are stored with `source_reported` provenance, `first_seen`, `last_seen`, `expires_at`, and strict applicability keys (`url:`, `origin:`, `domain:`, `cve:`, `pkg:`), separate from `verified` policy authority.
