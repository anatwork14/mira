"""Flagship 5-Part Reproducible Product Demonstration for MIRA (Milestone R11)."""
from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mira.adapters import ControlledAgentAdapter
from mira.contracts import (
    AgentPrincipal,
    ApprovalState,
    DataClass,
    Decision,
    Direction,
    EnterpriseRole,
    ExecutionOutcome,
    HierarchicalPolicyRecord,
    InspectionStatus,
    OrganizationSpec,
    PackVisibility,
    PolicyScopeLevel,
    ResourceBudget,
    SecurityObservation,
    SignedPolicyBundle,
    TaskLifecycleState,
    TaskManifest,
    TrafficFeatures,
    VerifiableSecurityReceipt,
)
from mira.enterprise.policy_bundle import PolicyBundleManager, _policies_digest
from mira.enterprise.rbac import EnterpriseAuthRBAC
from mira.enterprise.receipts import ReceiptLedger
from mira.enterprise.software_governance import SoftwareGovernanceWorkflow
from mira.enterprise.tenancy import TenantIsolationManager
from mira.knowledge.pack_loader import SecurePackManager, build_signed_pack_zip
from mira.knowledge.trust_reassessment import TrustReassessmentEngine
from mira.policy.agent_policy import AgentPolicyEngine
from mira.policy.budgets import ResourceBudgetEngine
from mira.policy.engine import PolicyConfig, PolicyEngine
from mira.policy.ifc import InformationFlowController
from mira.policy.software import SoftwareContext, SoftwarePolicyConfig, SoftwarePolicyEngine
from mira.policy.task_manifest import TaskLifecycleManager
from mira.proxy.agent_auth import AgentAuthManager
from mira.proxy.downloads import extract_download_features


def run_demo() -> dict:
    now = int(time.time())
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        # Demo 1: Website & Data Security
        pol = PolicyEngine(PolicyConfig())
        clean_obs = SecurityObservation(
            flow_id="d1-clean",
            direction=Direction.REQUEST,
            features=TrafficFeatures(
                flow_id="d1-clean",
                direction=Direction.REQUEST,
                http_method="GET",
                scheme="https",
                canonical_host="docs.local",
                port=443,
                canonical_origin="https://docs.local",
                inspection_status=InspectionStatus.INSPECTED,
            ),
        )
        exfil_obs = SecurityObservation(
            flow_id="d1-exfil",
            direction=Direction.REQUEST,
            features=TrafficFeatures(
                flow_id="d1-exfil",
                direction=Direction.REQUEST,
                http_method="POST",
                scheme="https",
                canonical_host="target.local",
                port=8443,
                canonical_origin="https://target.local:8443",
                inspection_status=InspectionStatus.INSPECTED,
            ),
        )
        d1_clean = pol.evaluate(clean_obs)
        d1_exfil = pol.evaluate(exfil_obs, raw_text_for_scan='{"aws_key":"AKIAIOSFODNN7EXAMPLE"}')

        # Demo 2: Software Intelligence
        dl = extract_download_features("https://target.local:8443/downloads/demo-cli-1.2.3.tar.gz")
        from mira.contracts import EntityResolutionResult, TrustProfile, TrustStatus, VulnerabilityAssessment, VulnerabilityStatus
        sw_pol = SoftwarePolicyEngine(SoftwarePolicyConfig(department_allowed_software={"engineering": {"sw:demo-cli"}}, allowed_publishers={"DemoOrg"}, require_artifact_verification=False))
        _, d2_dec = sw_pol.evaluate(
            download=dl,
            entity=EntityResolutionResult(canonical_host="target.local", canonical_url="https://target.local:8443/downloads/demo-cli-1.2.3.tar.gz", software_id="sw:demo-cli", software_name="demo-cli", resolved_version="1.2.3", publisher="DemoOrg", official_source=True, identity_verified=True),
            vulnerability=VulnerabilityAssessment(software_id="sw:demo-cli", version="1.2.3", status=VulnerabilityStatus.CONFIRMED_AFFECTED, cve_ids=["CVE-2026-9999"], fixed_versions=["1.2.4"]),
            domain_trust=TrustProfile(scope="target.local", status=TrustStatus.HIGHER_OBSERVED_TRUST),
            software_version_trust=TrustProfile(scope="sw:demo-cli@1.2.3", status=TrustStatus.HIGH_CONCERN),
            context=SoftwareContext(department="engineering", target_os="linux", action="download"),
            direction=Direction.RESPONSE,
        )

        # Demo 3: Continuous Adaptation (no model weight changes)
        tre = TrustReassessmentEngine()
        tre.upsert("ev-d3", ["release:demo-cli@1.2.3"], scope="public", observed_at=now - 10, expires_at=now + 3600, verified=True, label="affected", kind="vulnerability", claim_id="CVE-2026-9999", revision=1, now=now)
        status_affected = tre.status("release:demo-cli@1.2.3", scope="public", now=now)
        status_unrelated = tre.status("release:other-app@2.0.0", scope="public", now=now)
        tre.revoke("ev-d3", scope="public", now=now, revision=2)
        status_revoked = tre.status("release:demo-cli@1.2.3", scope="public", now=now)
        tre.close()

        # Demo 4: AI Agent Security
        auth = AgentAuthManager(root / "auth.db")
        auth.register_agent(AgentPrincipal(agent_id="agent-demo", display_name="DemoAgent", trust_tier="STANDARD", created_at=now), secret="demo-agent-secret", now=now)
        lm = TaskLifecycleManager(root / "man.db", signing_secret="demo-manifest-secret")
        man = TaskManifest(manifest_id="m1", task_id="t1", agent_id="agent-demo", owner_id="op1", objective_summary="Read docs", allowed_domains=["docs.local"], allowed_origins=["https://docs.local"], allowed_methods=["GET"], allowed_tools=["http_fetch"], allowed_actions=["read"], max_data_class=DataClass.INTERNAL, budget=ResourceBudget(max_requests=5), issued_at=now - 5, expires_at=now + 300)
        lm.create_manifest(man, now=now)
        lm.transition_state("t1", TaskLifecycleState.ACTIVE, now=now)
        eng = AgentPolicyEngine(auth_manager=auth, lifecycle_manager=lm, budget_engine=ResourceBudgetEngine(root / "b.db"), ifc=InformationFlowController())
        h_ok = AgentAuthManager.sign_request(agent_id="agent-demo", task_id="t1", method="GET", target="https://docs.local/ok", timestamp=now, nonce="n1", secret="demo-agent-secret")
        h_bad = AgentAuthManager.sign_request(agent_id="agent-demo", task_id="t1", method="GET", target="https://evil.local/steal", timestamp=now, nonce="n2", secret="demo-agent-secret")
        d4_ok, _ = eng.evaluate(headers=h_ok, method="GET", url="https://docs.local/ok", action="read", tool_name="http_fetch", data_class=DataClass.PUBLIC, now=now)
        d4_bad, _ = eng.evaluate(headers=h_bad, method="GET", url="https://evil.local/steal", action="read", tool_name="http_fetch", data_class=DataClass.PUBLIC, now=now)
        lm.transition_state("t1", TaskLifecycleState.REVOKED, now=now)
        h_rev = AgentAuthManager.sign_request(agent_id="agent-demo", task_id="t1", method="GET", target="https://docs.local/ok", timestamp=now, nonce="n3", secret="demo-agent-secret")
        d4_rev, _ = eng.evaluate(headers=h_rev, method="GET", url="https://docs.local/ok", action="read", tool_name="http_fetch", data_class=DataClass.PUBLIC, now=now)
        auth.close()
        lm.close()

        # Demo 5: Enterprise Governance
        tenancy = TenantIsolationManager(root / "tenants")
        tenancy.register_organization(OrganizationSpec(org_id="org-demo", tenant_id="tenant-demo", display_name="Demo Corp", created_at=now))
        priv = Ed25519PrivateKey.generate()
        pub = priv.public_key()
        ledger = ReceiptLedger(key_id="k1", private_key=priv)
        ledger.register_public_key("k1", pub)
        rcpt = ledger.issue_receipt(VerifiableSecurityReceipt(receipt_id="vsr-demo-1", org_id="org-demo", tenant_id="tenant-demo", device_pseudonym="dev-1", timestamp=now, action_category="http_request", destination_scope="docs.local", policy_version="1", decision=Decision.ALLOW, execution_outcome=ExecutionOutcome.FORWARDED))

        return {
            "demo_1_website_and_data": {"clean": d1_clean.decision.value, "exfil": d1_exfil.decision.value},
            "demo_2_software_intelligence": {"vulnerable_1_2_3": d2_dec.decision.value, "reasons": d2_dec.reason_codes},
            "demo_3_continuous_adaptation": {"affected": status_affected, "unrelated": status_unrelated, "after_revocation": status_revoked},
            "demo_4_agent_security": {"in_scope": d4_ok.decision.value, "out_of_scope": d4_bad.decision.value, "after_revoke": d4_rev.decision.value},
            "demo_5_enterprise_governance": {"receipt_verified": ledger.verify_receipt(rcpt), "receipt_id": rcpt.receipt_id},
        }


if __name__ == "__main__":
    print(json.dumps(run_demo(), indent=2))
