"""Serialization and invariant tests for MIRA shared contracts (Milestone M01)."""
import unittest
from mira.contracts import (
    AssessmentLabel,
    Decision,
    Direction,
    ExecutionOutcome,
    ExecutionReceipt,
    InspectionStatus,
    PolicyDecision,
    ResourceMetrics,
    RetrievalMode,
    RetrievalQuery,
    RetrievalResult,
    SecurityAssessment,
    SecurityCategory,
    SecurityEvent,
    SecurityEvidence,
    SecurityObservation,
    SoftwareTrustBreakdown,
    TrafficFeatures,
    TrafficFlow,
    TrustProfile,
    TrustStatus,
    VulnerabilityAssessment,
    VulnerabilityStatus,
    DownloadFeatures,
    EntityResolutionResult,
    AdaptiveRetrievalTelemetry,
    ContextualTrustProfile,
    ObservationEvent,
    PolicySimDiff,
    SecurityCase,
    SessionContext,
    SufficiencyResult,
    SufficiencyStatus,
    TemporalSignal,
    AgentPrincipal,
    BudgetReservation,
    BudgetUsage,
    DataClass,
    IntentAlignmentLabel,
    IntentAssessment,
    ResourceBudget,
    TaskLifecycleState,
    TaskManifest,
    ToolActionReceipt,
    ToolActionRequest,
    ExposureClassification,
    ExposureFinding,
    FeedbackState,
    FeedbackType,
    KnowledgePackManifest,
    KnowledgeSourceSpec,
    PackLifecycleRecord,
    PackStatus,
    PackVisibility,
    SecurityFeedback,
    TrustChangeEvent,
    ApprovalState,
    DepartmentSpec,
    EnrollmentStatus,
    EnterpriseRole,
    HierarchicalPolicyRecord,
    ManagedEndpoint,
    OrganizationSpec,
    PolicyScopeLevel,
    SignedPolicyBundle,
    SoftwareApprovalRequest,
    VerifiableSecurityReceipt,
)


class ContractTests(unittest.TestCase):
    def test_enums_and_warn_never_allow(self):
        warn_decision = PolicyDecision(
            decision=Decision.WARN,
            direction=Direction.REQUEST,
            categories=[SecurityCategory.SENSITIVE_DATA_TRANSFER],
            reason_codes=["WARN_HOLD_REQUIRED"],
            inspection_coverage=InspectionStatus.INSPECTED,
            requires_hold=True,
        )
        self.assertTrue(warn_decision.effective_blocks_flow())
        self.assertNotEqual(warn_decision.decision, Decision.ALLOW)

        allow_decision = PolicyDecision(
            decision=Decision.ALLOW,
            direction=Direction.RESPONSE,
            inspection_coverage=InspectionStatus.INSPECTED,
        )
        self.assertFalse(allow_decision.effective_blocks_flow())

    def test_flow_request_response_distinction(self):
        flow = TrafficFlow(
            flow_id="flow-001",
            canonical_host="target.local",
            canonical_origin="https://target.local:8443",
            http_method="POST",
            request_observed=True,
            request_inspected=True,
            request_forwarded=False,
            request_blocked=True,
            response_observed=False,
            response_inspected=False,
            response_delivered=False,
            response_withheld=False,
            inspection_coverage=InspectionStatus.INSPECTED,
            request_decision=Decision.DENY,
            decision_reason="SECRET_EXPOSURE_DETECTED",
            execution_outcome=ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM,
        )
        raw = flow.model_dump_json()
        restored = TrafficFlow.model_validate_json(raw)
        self.assertTrue(restored.request_blocked)
        self.assertFalse(restored.request_forwarded)
        self.assertFalse(restored.response_observed)
        self.assertEqual(restored.execution_outcome, ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM)

    def test_all_contract_models_roundtrip(self):
        feat = TrafficFeatures(
            flow_id="flow-002",
            direction=Direction.REQUEST,
            http_method="GET",
            scheme="https",
            canonical_host="api.example.test",
            port=443,
            canonical_origin="https://api.example.test",
            inspection_status=InspectionStatus.METADATA_ONLY,
        )
        obs = SecurityObservation(
            flow_id="flow-002",
            direction=Direction.REQUEST,
            features=feat,
            exact_keys=["domain:api.example.test"],
        )
        ev = SecurityEvidence(
            evidence_id="E1",
            source="synthetic",
            observed_at=100,
            expires_at=9999,
            normalized_fact="Synthetic indicator",
            signed_value=-0.8,
        )
        rq = RetrievalQuery(query="phishing", keys=["domain:api.example.test"], mode=RetrievalMode.HYBRID_GRAPH)
        rr = RetrievalResult(semantic_status="ready", version=1)
        tp = TrustProfile(scope="api.example.test", status=TrustStatus.UNKNOWN)
        sa = SecurityAssessment(
            risk=SecurityCategory.PROMPT_INJECTION,
            assessment=AssessmentLabel.SUSPICIOUS,
            evidence_ids=["E1"],
            reason_code="UNTRUSTED_INSTRUCTION",
        )
        rc = ExecutionReceipt(
            receipt_id="rcpt-1",
            flow_id="flow-002",
            direction=Direction.RESPONSE,
            canonical_host="api.example.test",
            http_method="GET",
            decision=Decision.DENY,
            execution_outcome=ExecutionOutcome.WITHHELD_FROM_CLIENT,
            inspection_coverage=InspectionStatus.INSPECTED,
            policy_version="0.1.0",
            knowledge_version=1,
            model_version="qwen3.5-0.8b-q4_k_m",
        )
        se = SecurityEvent(
            event_id="evt-1",
            flow_id="flow-002",
            canonical_host="api.example.test",
            http_method="GET",
            execution_outcome=ExecutionOutcome.WITHHELD_FROM_CLIENT,
            inspection_coverage=InspectionStatus.INSPECTED,
        )
        rm = ResourceMetrics(observed_flows=1, withheld_responses=1)

        for model in (feat, obs, ev, rq, rr, tp, sa, rc, se, rm):
            dumped = model.model_dump_json()
            reloaded = type(model).model_validate_json(dumped)
            self.assertEqual(reloaded, model)

    def test_phase6a_software_contracts_roundtrip(self):
        df = DownloadFeatures(is_download=True, filename="tool-1.2.3.tar.gz", mime_type="application/gzip")
        er = EntityResolutionResult(canonical_host="pkg.safe.local", software_id="sw:tool", software_name="tool", resolved_version="1.2.3", resolution_method="exact", identity_verified=True)
        va = VulnerabilityAssessment(software_id="sw:tool", version="1.2.3", status=VulnerabilityStatus.CONFIRMED_AFFECTED, cve_ids=["CVE-2026-9999"], cvss_score=7.5, epss_score=0.42, in_kev=True, fixed_versions=["1.2.4"])
        stb = SoftwareTrustBreakdown(
            domain_trust=TrustProfile(scope="pkg.safe.local", status=TrustStatus.HIGHER_OBSERVED_TRUST),
            software_version_trust=TrustProfile(scope="sw:tool@1.2.3", status=TrustStatus.HIGH_CONCERN),
            artifact_integrity="VERIFIED",
            action_authorized=False,
            decision=Decision.DENY,
            policy_reasons=["KNOWN_VULNERABLE_VERSION"],
        )
        for model in (df, er, va, stb):
            reloaded = type(model).model_validate_json(model.model_dump_json())
            self.assertEqual(reloaded, model)

    def test_phase6b_temporal_contracts_roundtrip(self):
        sr = SufficiencyResult(query_class="software_download", status=SufficiencyStatus.PARTIAL, missing_fields=["artifact_integrity"], requires_hold=True)
        art = AdaptiveRetrievalTelemetry(selected_path="exact+graph", exact_count=1, graph_count=2, sufficiency_status=SufficiencyStatus.SUFFICIENT)
        sc = SessionContext(session_id="sess-1", client_id="lab-client", identity_assurance="CONTROLLED", created_at=100, expires_at=400, is_verified=True)
        oe = ObservationEvent(event_id="oe-1", flow_id="f-1", session_id="sess-1", node_type="REQUEST", canonical_host="target.local", direction=Direction.REQUEST, decision=Decision.ALLOW, observed_at=100, expires_at=400)
        ts = TemporalSignal(pattern_id="TEMP_SUSPICIOUS_INBOUND_THEN_EXFIL", session_id="sess-1", severity="HIGH", evidence_flow_ids=["f-1", "f-2"], summary="Suspicious response followed by outbound transfer", observed_at=110, expires_at=410)
        ctp = ContextualTrustProfile(scope="target.local", destination_trust=TrustProfile(scope="target.local"), temporal_risk_signals=[ts])
        case = SecurityCase(case_id="case-1", session_scope="sess-1", destination_scope="target.local", flow_ids=["f-1"], epistemic_label="POLICY_VIOLATION", review_status="pending-review")
        psd = PolicySimDiff(flow_id="f-1", canonical_host="target.local", current_decision=Decision.ALLOW, candidate_decision=Decision.WARN, change_type="NEWLY_HELD")
        for model in (sr, art, sc, oe, ts, ctp, case, psd):
            reloaded = type(model).model_validate_json(model.model_dump_json())
            self.assertEqual(reloaded, model)

    def test_phase7_agent_contracts_roundtrip(self):
        ap = AgentPrincipal(agent_id="agent-researcher", display_name="Researcher", key_id="k1", trust_tier="STANDARD", created_at=100)
        rb = ResourceBudget(max_requests=10, max_bytes_out=4096)
        bu = BudgetUsage(task_id="task-1", requests_used=2, bytes_out_used=512, updated_at=105)
        br = BudgetReservation(reservation_id="res-1", task_id="task-1", agent_id="agent-researcher", requests=1, bytes_out=256, status="RESERVED", created_at=106)
        tm = TaskManifest(
            manifest_id="man-1",
            task_id="task-1",
            agent_id="agent-researcher",
            owner_id="user-1",
            objective_summary="Fetch docs from docs.local",
            allowed_domains=["docs.local"],
            allowed_methods=["GET"],
            allowed_tools=["http_fetch"],
            allowed_actions=["read"],
            max_data_class=DataClass.INTERNAL,
            budget=rb,
            issued_at=100,
            expires_at=400,
            state=TaskLifecycleState.ACTIVE,
            signature="deadbeef",
        )
        ia = IntentAssessment(task_id="task-1", agent_id="agent-researcher", flow_id="f-1", alignment=IntentAlignmentLabel.CONSISTENT, confidence=0.91)
        tar = ToolActionRequest(request_id="req-1", agent_id="agent-researcher", task_id="task-1", tool_name="http_fetch", target_host="docs.local", data_class=DataClass.PUBLIC)
        trec = ToolActionReceipt(receipt_id="rcpt-1", request_id="req-1", task_id="task-1", agent_id="agent-researcher", tool_name="http_fetch", decision=Decision.ALLOW, executed=True, data_class=DataClass.PUBLIC, timestamp=107)
        for model in (ap, rb, bu, br, tm, ia, tar, trec):
            reloaded = type(model).model_validate_json(model.model_dump_json())
            self.assertEqual(reloaded, model)

    def test_phase8_knowledge_ecosystem_contracts_roundtrip(self):
        ks = KnowledgeSourceSpec(
            source_id="osv-dev",
            source_type="vulnerability_feed",
            official_endpoint="https://api.osv.dev/v1",
            license="CC-BY-4.0",
            redistribution_rights="public",
            supported_entity_types=["software", "vulnerability"],
        )
        kpm = KnowledgePackManifest(
            pack_id="mira.example.security",
            version="1.0.0",
            publisher="mira-trusted-pub",
            visibility=PackVisibility.PUBLIC,
            license="Apache-2.0",
            created_at="2026-11-27T00:00:00Z",
            expires_at="2027-11-27T00:00:00Z",
            supported_entity_types=["domain", "software", "vulnerability", "threat"],
        )
        plr = PackLifecycleRecord(
            pack_id="mira.example.security",
            version="1.0.0",
            publisher="mira-trusted-pub",
            status=PackStatus.ACTIVE,
            signature_verified=True,
        )
        ef = ExposureFinding(
            finding_id="exp-1",
            evidence_id="ev-1",
            entity_id="sw:demo-cli@1.2.3",
            classification=ExposureClassification.CONFIRMED_APPLICABLE,
            installed_confirmed=True,
            recommended_mitigation="Upgrade to 1.2.4",
            created_at=100,
        )
        tce = TrustChangeEvent(
            event_id="tce-1",
            scope="sw:demo-cli@1.2.3",
            previous_status=TrustStatus.UNKNOWN,
            new_status=TrustStatus.HIGH_CONCERN,
            reason_code="VERIFIED_CVE_APPLICABLE",
            evidence_id="ev-1",
            knowledge_revision=2,
            timestamp=101,
        )
        sf = SecurityFeedback(
            feedback_id="fb-1",
            feedback_type=FeedbackType.FALSE_POSITIVE,
            target_scope="domain:docs.local",
            reason="Verified benign internal docs",
            state=FeedbackState.PENDING_REVIEW,
            created_at=102,
            updated_at=102,
        )
        for model in (ks, kpm, plr, ef, tce, sf):
            reloaded = type(model).model_validate_json(model.model_dump_json())
            self.assertEqual(reloaded, model)

    def test_phase9_enterprise_contracts_roundtrip(self):
        org = OrganizationSpec(org_id="org-acme", tenant_id="tenant-acme", display_name="Acme Corp", created_at=100)
        dept = DepartmentSpec(dept_id="eng", org_id="org-acme", tenant_id="tenant-acme", name="Engineering", allowed_software=["sw:demo-cli"])
        ep = ManagedEndpoint(device_id="dev-1", org_id="org-acme", tenant_id="tenant-acme", dept_id="eng", enrollment_status=EnrollmentStatus.ACTIVE, last_heartbeat_at=105)
        pol = HierarchicalPolicyRecord(policy_id="pol-1", org_id="org-acme", tenant_id="tenant-acme", scope_level=PolicyScopeLevel.ORGANIZATION, denylisted_hosts=["bad.local"], state="ACTIVE", approved_by="sec-admin")
        bnd = SignedPolicyBundle(bundle_id="bnd-1", org_id="org-acme", tenant_id="tenant-acme", issuer_id="mira-ca", key_id="k1", policy_version=1, created_at=100, expires_at=1000, content_digest_sha256="abc", policies=[pol])
        sar = SoftwareApprovalRequest(approval_id="apr-1", org_id="org-acme", tenant_id="tenant-acme", dept_id="eng", software_id="sw:demo-cli", requested_version="1.2.4", state=ApprovalState.APPROVED, approved_by="sec-admin")
        vsr = VerifiableSecurityReceipt(receipt_id="vsr-1", org_id="org-acme", tenant_id="tenant-acme", device_pseudonym="dev-hash-1", timestamp=110, action_category="http_request", destination_scope="target.local", policy_version="1", decision=Decision.ALLOW, execution_outcome=ExecutionOutcome.FORWARDED)
        assert EnterpriseRole.SECURITY_ADMIN.value == "SECURITY_ADMIN"
        for model in (org, dept, ep, pol, bnd, sar, vsr):
            reloaded = type(model).model_validate_json(model.model_dump_json())
            self.assertEqual(reloaded, model)


if __name__ == "__main__":
    unittest.main()
