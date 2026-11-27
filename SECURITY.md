# Security Policy & Responsible Disclosure

## Reporting a Vulnerability
If you discover a security vulnerability in MIRA, please do **not** open a public GitHub issue with exploit details.

- Contact the maintainers privately via GitHub Security Advisories for `anatwork14/mira`.
- Include reproduction steps, affected component/commit, and impact assessment.

## Scope & Trust Boundaries
- MIRA enforces explicit HTTP/HTTPS proxy traffic and controlled Agent/MCP adapters.
- Bypassing pinned TLS or intercepting non-HTTP/QUIC traffic without platform authorization is intentionally unsupported.
- Internal agent cross-reviews documented in `reports/` are engineering audits, not external third-party certifications.
