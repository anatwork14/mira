"""Mitmproxy script entrypoint — wires AdaptiveSecurityRouter, Qwen3.5-0.8B, and Phase 6A Software Policy."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

from mira.ai.classifier import SecurityClassifier
from mira.ai.intent import IntentAssessor
from mira.ai.sequences import SequenceDetector
from mira.contracts import (
    DataClass,
    Decision,
    Direction,
    EntityResolutionResult,
    ToolActionRequest,
    TrustProfile,
    TrustStatus,
    VulnerabilityAssessment,
    VulnerabilityStatus,
)
from mira.enterprise.catalog import ReviewedSoftwareCatalog
from mira.knowledge.live_bootstrap import (
    bootstrap_operational_knowledge,
    query_trust_evidence,
    try_init_local_e5,
)
from mira.policy.agent_policy import AgentPolicyEngine
from mira.policy.budgets import ResourceBudgetEngine
from mira.policy.engine import PolicyConfig, PolicyEngine
from mira.policy.ifc import InformationFlowController
from mira.policy.software import SoftwareContext, SoftwarePolicyConfig, SoftwarePolicyEngine
from mira.policy.task_manifest import TaskLifecycleManager
from mira.proxy.addon import MiraProxyAddon, ProxyConfig
from mira.proxy.agent_auth import AgentAuthManager
from mira.proxy.downloads import extract_download_features
from mira.proxy.session import SessionManager
from mira.proxy.temporal_hooks import TemporalProxyHooks
from mira.retrieval import KnowledgeStore
from mira.router import AdaptiveSecurityRouter
from mira.storage.observation_graph import ObservationGraph
from mira.storage.telemetry import TelemetryStore


class SoftwareAwareMiraAddon(MiraProxyAddon):
    """Extends MiraProxyAddon with U05/U08 software download inspection and T03/T04/T06 temporal hooks."""

    def __init__(
        self,
        *args,
        sw_policy: SoftwarePolicyEngine,
        temporal_hooks: TemporalProxyHooks | None = None,
        sequence_detector: SequenceDetector | None = None,
        agent_policy: AgentPolicyEngine | None = None,
        intent_assessor: IntentAssessor | None = None,
        catalog: ReviewedSoftwareCatalog | None = None,
        knowledge_store: KnowledgeStore | None = None,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.sw_policy = sw_policy
        self.temporal_hooks = temporal_hooks
        self.sequence_detector = sequence_detector
        self.agent_policy = agent_policy
        self.intent_assessor = intent_assessor
        self.catalog = catalog
        self.knowledge_store = knowledge_store
        self._agent_reservations: dict[str, tuple[str, int]] = {}

    def request(self, flow) -> None:
        if self.agent_policy is not None and (
            flow.request.headers.get("X-MIRA-Agent-Id")
            or flow.request.headers.get("X-MIRA-Task-Id")
            or "/agent/" in (getattr(flow.request, "path", "") or "")
        ):
            flow_id = str(getattr(flow, "id", id(flow)))
            url = getattr(flow.request, "pretty_url", "") or getattr(flow.request, "url", "")
            method = (getattr(flow.request, "method", "GET") or "GET").upper()
            raw_body = getattr(flow.request, "raw_content", None) or getattr(flow.request, "content", None) or b""
            body_text = raw_body.decode("utf-8", errors="ignore")
            data_class_raw = str(flow.request.headers.get("X-MIRA-Data-Class", "INTERNAL")).upper()
            try:
                data_class = DataClass(data_class_raw)
            except ValueError:
                data_class = DataClass.UNKNOWN
            action = str(flow.request.headers.get("X-MIRA-Action", "write" if method in {"POST", "PUT", "PATCH", "DELETE"} else "read")).lower()
            tool_name = str(flow.request.headers.get("X-MIRA-Tool", "http_fetch"))
            intent_res = None
            task_id = str(flow.request.headers.get("X-MIRA-Task-Id", ""))
            if self.intent_assessor is not None and task_id:
                manifest = self.agent_policy.lifecycle_manager.get_manifest(task_id)
                if manifest is not None:
                    treq = ToolActionRequest(
                        request_id=flow_id,
                        agent_id=str(flow.request.headers.get("X-MIRA-Agent-Id", "")),
                        task_id=task_id,
                        tool_name=tool_name,
                        action=action,
                        target_host=(flow.request.host or "").lower(),
                        target_path=getattr(flow.request, "path", "/") or "/",
                        http_method=method,
                        data_class=data_class,
                        estimated_bytes_out=len(raw_body),
                        is_write=method in {"POST", "PUT", "PATCH", "DELETE"},
                        is_external=True,
                    )
                    intent_res = self.intent_assessor.assess(manifest, treq, untrusted_payload=body_text[:512], url=url, flow_id=flow_id)
            decision, reservation = self.agent_policy.evaluate(
                headers=flow.request.headers,
                method=method,
                url=url,
                action=action,
                tool_name=tool_name,
                data_class=data_class,
                content_text=body_text,
                bytes_out=len(raw_body),
                is_external=True,
                is_write=method in {"POST", "PUT", "PATCH", "DELETE"},
                is_tool_call=bool(flow.request.headers.get("X-MIRA-Tool")),
                intent_assessment=intent_res,
            )
            if decision.effective_blocks_flow():
                status_code = 403 if decision.decision == Decision.DENY else 423
                body = json.dumps(
                    {
                        "error": "MIRA_AGENT_POLICY_BLOCKED",
                        "decision": decision.decision.value,
                        "reason_codes": decision.reason_codes,
                    }
                ).encode("utf-8")
                try:
                    from mitmproxy import http

                    flow.response = http.Response.make(
                        status_code,
                        body,
                        {"Content-Type": "application/json", "X-MIRA-Policy": decision.decision.value},
                    )
                except Exception:
                    flow.response.status_code = status_code
                    flow.response.content = body
                return
            if reservation is not None:
                self._agent_reservations[flow_id] = (reservation.reservation_id, len(raw_body))

        super().request(flow)
        if self.temporal_hooks is not None:
            decision = Decision.DENY if (flow.response is not None and flow.response.status_code == 403) else Decision.ALLOW
            reasons = ["POLICY_BLOCKED"] if decision == Decision.DENY else []
            client_hdr = flow.request.headers.get("X-MIRA-Client-Id")
            ctx, ev = self.temporal_hooks.on_request(
                flow_id=str(getattr(flow, "id", id(flow))),
                canonical_host=(flow.request.host or "unknown").lower(),
                controlled_client_id=client_hdr if client_hdr == "mira-lab-client" else None,
                untrusted_session_header=flow.request.headers.get("X-Session-Id"),
                source_ip="172.19.0.2",
                decision=decision,
                reason_codes=reasons,
            )
            if self.sequence_detector is not None and ctx.is_verified:
                self.sequence_detector.observe(ev, now=ev.observed_at)

    def response(self, flow) -> None:
        flow_id = str(getattr(flow, "id", id(flow)))
        if self.agent_policy is not None and flow_id in self._agent_reservations:
            res_id, actual_out = self._agent_reservations.pop(flow_id)
            resp_bytes = len((flow.response.raw_content or flow.response.content or b"") if flow.response else b"")
            try:
                self.agent_policy.budget_engine.commit(res_id, actual_bytes_out=actual_out, bytes_in=resp_bytes)
            except Exception:
                self.agent_policy.budget_engine.release(res_id)
        super().response(flow)
        if self.temporal_hooks is not None and flow.response is not None:
            decision = Decision.DENY if flow.response.status_code == 403 else (Decision.WARN if flow.response.status_code == 423 else Decision.ALLOW)
            reasons = ["PROMPT_INJECTION"] if flow.response.status_code == 403 else []
            ctx, ev = self.temporal_hooks.on_response(
                flow_id=str(getattr(flow, "id", id(flow))),
                canonical_host=(flow.request.host or "unknown").lower(),
                decision=decision,
                reason_codes=reasons,
            )
            if self.sequence_detector is not None and ctx.is_verified:
                self.sequence_detector.observe(ev, now=ev.observed_at)
        if flow.response is None or flow.response.status_code in (403, 423):
            return
        url = getattr(flow.request, "pretty_url", "") or getattr(flow.request, "url", "")
        if "/downloads/" not in url:
            return

        content = flow.response.raw_content or flow.response.content or b""
        dl = extract_download_features(
            url,
            headers=flow.response.headers,
            body_bytes=content,
        )
        host = (flow.request.host or "").lower()
        official = host in {"target.local", "api.target.local", "releases.safe.local"}

        if dl.declared_product == "demo-cli":
            sw_id = "sw:demo-cli"
            entity = EntityResolutionResult(
                canonical_host=host,
                canonical_url=url,
                software_id=sw_id,
                software_name="demo-cli",
                resolved_version=dl.declared_version or "UNKNOWN",
                publisher="DemoOrg",
                official_source=official,
                identity_verified=official and dl.declared_version != "UNKNOWN",
                resolution_method="exact",
                evidence_ids=["SW-DEMO-CLI"],
            )
            if dl.declared_version == "1.2.3":
                vuln = VulnerabilityAssessment(
                    software_id=sw_id,
                    version="1.2.3",
                    status=VulnerabilityStatus.CONFIRMED_AFFECTED,
                    cve_ids=["CVE-2026-9999"],
                    cvss_score=8.1,
                    fixed_versions=["1.2.4"],
                    evidence_ids=["OSV-DEMO-CLI-1.2.3"],
                )
            else:
                vuln = VulnerabilityAssessment(
                    software_id=sw_id,
                    version=dl.declared_version or "UNKNOWN",
                    status=VulnerabilityStatus.CONFIRMED_NOT_AFFECTED,
                    evidence_ids=["OSV-DEMO-CLI-1.2.4"],
                )
        elif dl.declared_product == "other-app":
            sw_id = "sw:other-app"
            entity = EntityResolutionResult(
                canonical_host=host,
                canonical_url=url,
                software_id=sw_id,
                software_name="other-app",
                resolved_version=dl.declared_version or "UNKNOWN",
                publisher="DemoOrg",
                official_source=official,
                identity_verified=official and dl.declared_version != "UNKNOWN",
                resolution_method="exact",
                evidence_ids=["SW-OTHER-APP"],
            )
            vuln = VulnerabilityAssessment(
                software_id=sw_id,
                version=dl.declared_version or "UNKNOWN",
                status=VulnerabilityStatus.CONFIRMED_NOT_AFFECTED,
                evidence_ids=["OSV-OTHER-APP"],
            )
        else:
            cat_fact = (
                self.catalog.exact(f"software:{dl.declared_product}", now=int(time.time()))
                if self.catalog is not None and dl.declared_product
                else None
            )
            if cat_fact is not None:
                sw_id = cat_fact["entity_id"]
                official_url = cat_fact.get("official_url")
                official_host = (urlsplit(official_url).hostname or "").lower() if official_url else ""
                is_official_match = bool(official_host and official_host == host.lower())
                ev_ids = []
                if self.knowledge_store is not None:
                    res = self.knowledge_store.search(
                        query="",
                        keys=[sw_id],
                        scope="demo",
                        mode="exact",
                        top_k=5,
                    )
                    ev_ids = [h["id"] for h in res.get("hits", [])]
                entity = EntityResolutionResult(
                    canonical_host=host,
                    canonical_url=url,
                    software_id=sw_id,
                    software_name=cat_fact["name"],
                    resolved_version=dl.declared_version or "UNKNOWN",
                    publisher=cat_fact["publisher_id"].replace("publisher:", "", 1),
                    official_source=is_official_match,
                    identity_verified=is_official_match and (dl.declared_version or "UNKNOWN") != "UNKNOWN",
                    resolution_method="catalog_exact",
                    evidence_ids=ev_ids,
                )
            else:
                entity = EntityResolutionResult(
                    canonical_host=host,
                    canonical_url=url,
                    software_id=None,
                    software_name="UNKNOWN",
                    resolved_version="UNKNOWN",
                    publisher="UNKNOWN",
                    official_source=False,
                    identity_verified=False,
                    resolution_method="unknown",
                )
            vuln = VulnerabilityAssessment(
                software_id=entity.software_id or "UNKNOWN",
                version=entity.resolved_version,
                status=VulnerabilityStatus.UNKNOWN_VERSION,
            )

        dept = str(flow.request.headers.get("X-MIRA-Department", "engineering")).lower()
        ctx = SoftwareContext(department=dept, target_os="linux", action="download")
        dom_trust = TrustProfile(
            scope=host,
            trust_score=85.0 if official else None,
            evidence_coverage=1.0 if official else 0.0,
            status=TrustStatus.HIGHER_OBSERVED_TRUST if official else TrustStatus.UNKNOWN,
        )
        ver_trust = TrustProfile(
            scope=entity.software_id or "UNKNOWN",
            trust_score=85.0 if vuln.status == VulnerabilityStatus.CONFIRMED_NOT_AFFECTED else 10.0,
            evidence_coverage=1.0 if entity.identity_verified else 0.0,
            status=TrustStatus.HIGHER_OBSERVED_TRUST if vuln.status == VulnerabilityStatus.CONFIRMED_NOT_AFFECTED else TrustStatus.HIGH_CONCERN,
        )
        _, decision = self.sw_policy.evaluate(
            download=dl,
            entity=entity,
            vulnerability=vuln,
            domain_trust=dom_trust,
            software_version_trust=ver_trust,
            context=ctx,
            direction=Direction.RESPONSE,
        )
        if decision.effective_blocks_flow():
            status_code = 403 if decision.decision == Decision.DENY else 423
            body = json.dumps(
                {
                    "error": "MIRA_SOFTWARE_POLICY_BLOCKED",
                    "decision": decision.decision.value,
                    "reason_codes": decision.reason_codes,
                    "software_id": entity.software_id,
                    "resolved_version": entity.resolved_version,
                }
            ).encode("utf-8")
            try:
                from mitmproxy import http

                flow.response = http.Response.make(
                    status_code,
                    body,
                    {"Content-Type": "application/json", "X-MIRA-Policy": decision.decision.value},
                )
            except Exception:
                flow.response.status_code = status_code
                flow.response.content = body


def _build_m37_addon() -> SoftwareAwareMiraAddon:
    denylist_raw = os.environ.get("MIRA_DENYLIST_HOSTS", "")
    denylisted = {h.strip() for h in denylist_raw.split(",") if h.strip()}
    max_bytes = int(os.environ.get("MIRA_MAX_INSPECT_BYTES", "65536"))
    tel_path = os.environ.get("MIRA_TELEMETRY_DB", "/var/lib/mira/telemetry.db")
    kb_path = os.environ.get("MIRA_KNOWLEDGE_DB", "/var/lib/mira/knowledge.db")
    llm_endpoint = os.environ.get("MIRA_LLM_ENDPOINT", "http://mira-llm:8080")
    model_version = os.environ.get("MIRA_MODEL_VERSION", "Qwen3.5-0.8B-Q4_0")

    Path(tel_path).parent.mkdir(parents=True, exist_ok=True)
    Path(kb_path).parent.mkdir(parents=True, exist_ok=True)

    policy = PolicyEngine(PolicyConfig(denylisted_hosts=denylisted))
    telemetry = TelemetryStore(tel_path)
    embedder = try_init_local_e5(
        os.environ.get("MIRA_E5_MODEL_PATH"),
        revision=os.environ.get("MIRA_E5_REVISION", "614241f622f53c4eeff9890bdc4f31cfecc418b3"),
    )
    knowledge = KnowledgeStore(kb_path, embedder=embedder)
    bootstrap_operational_knowledge(knowledge)
    classifier = SecurityClassifier(
        endpoint=llm_endpoint,
        model_version=model_version,
        timeout=5,
        allowed_hosts=("mira-llm",),
    )
    router = AdaptiveSecurityRouter(
        policy_engine=policy,
        knowledge_store=knowledge,
        classifier=classifier,
        telemetry_store=telemetry,
        trust_evidence_provider=lambda origin: query_trust_evidence(knowledge, origin),
    )
    now_ts = int(time.time())
    catalog = ReviewedSoftwareCatalog(observed_at=now_ts, expires_at=now_ts + 86400 * 30)
    sw_policy = SoftwarePolicyEngine(
        SoftwarePolicyConfig(
            department_allowed_software={
                "engineering": {"sw:demo-cli", "sw:other-app"},
                "finance": {"sw:other-app"},
            },
            allowed_publishers={"DemoOrg"},
            require_artifact_verification=False,
        )
    )
    obs_graph = ObservationGraph(
        os.environ.get("MIRA_OBSERVATION_GRAPH_DB", "/var/lib/mira/observation_graph.db"),
        window_seconds=300,
        max_observations_per_session=64,
        max_sessions=256,
    )
    sess_mgr = SessionManager(controlled_clients={"mira-lab-client"}, ttl_seconds=300)
    temporal_hooks = TemporalProxyHooks(session_manager=sess_mgr, observation_graph=obs_graph)
    seq_detector = SequenceDetector(window_seconds=300, signal_ttl=120)

    auth_mgr = AgentAuthManager(os.environ.get("MIRA_AGENT_AUTH_DB", "/var/lib/mira/agent_auth.db"))
    manifest_secret = os.environ.get("MIRA_MANIFEST_SECRET", "mira-lab-manifest-secret")
    lifecycle_mgr = TaskLifecycleManager(os.environ.get("MIRA_TASK_MANIFEST_DB", "/var/lib/mira/task_manifest.db"), signing_secret=manifest_secret)
    budget_eng = ResourceBudgetEngine(os.environ.get("MIRA_BUDGETS_DB", "/var/lib/mira/budgets.db"))
    ifc = InformationFlowController()
    agent_policy = AgentPolicyEngine(auth_manager=auth_mgr, lifecycle_manager=lifecycle_mgr, budget_engine=budget_eng, ifc=ifc)
    intent_assessor = IntentAssessor(model_client=classifier)

    return SoftwareAwareMiraAddon(
        policy_engine=policy,
        telemetry=telemetry,
        config=ProxyConfig(max_inspect_bytes=max_bytes),
        router=router,
        sw_policy=sw_policy,
        temporal_hooks=temporal_hooks,
        sequence_detector=seq_detector,
        agent_policy=agent_policy,
        intent_assessor=intent_assessor,
        catalog=catalog,
        knowledge_store=knowledge,
    )


addons = [_build_m37_addon()]
