# MIRA Enterprise Architecture

MIRA extends its local-first Personal Core (`Qwen3.5-0.8B`, `multilingual-e5-small`, SQLite WAL, Hybrid GraphRAG, Adaptive Retrieval, Dynamic Trust, Temporal Intelligence, Agent Security, Knowledge Ecosystem) into an enterprise-capable trust intelligence infrastructure without introducing a second security core or distributed database bloat:

- **Control & Governance Plane:** `TenantIsolationManager` (`mira/enterprise/tenancy.py`), `EnterpriseAuthRBAC` (`mira/enterprise/rbac.py`), `CentralPolicyManager` (`mira/enterprise/central_policy.py`), `SoftwareGovernanceWorkflow` (`mira/enterprise/software_governance.py`), `EndpointEnrollmentManager` (`mira/enterprise/endpoints.py`), `PolicyBundleManager` (`mira/enterprise/policy_bundle.py`), `ReceiptLedger` (`mira/enterprise/receipts.py`), and Enterprise Intelligence Hub (`/enterprise`).
- **Knowledge & Exposure Plane:** `ReviewedSoftwareCatalog` (`mira/enterprise/catalog.py`), `PrivateOrgKnowledgeManager` (`mira/enterprise/private_kb.py`), and `EnterpriseExposureGraph` (`mira/enterprise/exposure_graph.py`).
