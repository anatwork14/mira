# MIRA Software Governance & Approval Workflow

`mira/enterprise/software_governance.py` (`SoftwareGovernanceWorkflow`) separates software identity, department/OS eligibility, official source verification, artifact integrity, vulnerability applicability, installed state, and download observation:

1. **Advisory Only:** Qwen may summarize evidence (`ai_advisory_summary`), but `decide()` rejects `"qwen"`, `"llm"`, `"ai"`, and `"model"` as approvers.
2. **Temporary Exceptions:** Supports time-bounded approvals via `exception_expires_at`.
3. **Scope Boundary:** MIRA enforces supported network downloads at the proxy; blocking local OS installation or execution requires separate MDM/EDR integration.
