"""Adaptive Security Router (Milestone M10) & Resource Governor (Milestone M13).

Routes each HTTP(S) observation through three logical paths:
1. Fast Path: deterministic policy, exact indicators, trust snapshot, version-aware cache.
   Low-risk traffic avoids unnecessary LLM inference.
2. Smart Path: sanitized excerpt -> Hybrid GraphRAG -> Qwen SecurityClassifier -> PolicyEngine.
   Advisory model output can never grant ALLOW or override hard-deny.
3. Background Path: bounded telemetry persistence (TelemetryStore) and cache pruning.
"""
from __future__ import annotations

import hashlib
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Optional

from mira.ai.classifier import SecurityClassifier
from mira.ai.trust import compute_trust
from mira.contracts import (
    Decision,
    Direction,
    ExecutionOutcome,
    ExecutionReceipt,
    InspectionStatus,
    PolicyDecision,
    RetrievalResult,
    SecurityAssessment,
    SecurityCategory,
    SecurityEvidence,
    SecurityObservation,
    TrustProfile,
    TrustStatus,
)
from mira.policy.engine import PolicyEngine
from mira.retrieval import KnowledgeStore
from mira.storage.telemetry import TelemetryStore


@dataclass(frozen=True)
class RouterLimits:
    """Configurable Resource Governor limits (Milestone M13)."""

    max_cache_entries: int = 1024
    cache_ttl_seconds: int = 300
    max_graph_nodes: int = 20
    max_retrieval_top_k: int = 5
    max_context_chars: int = 1200


@dataclass
class RouteResult:
    """Outcome of routing one direction of a flow through MIRA."""

    decision: PolicyDecision
    path_taken: str  # "fast" | "smart" | "cache"
    trust_profile: Optional[TrustProfile] = None
    retrieval: Optional[RetrievalResult] = None
    assessment: Optional[SecurityAssessment] = None
    cache_hit: bool = False
    model_invoked: bool = False
    latency_ms: float = 0.0


class AdaptiveSecurityRouter:
    """Coordinates Fast Path, Smart Path, and Background Telemetry for MIRA."""

    def __init__(
        self,
        *,
        policy_engine: Optional[PolicyEngine] = None,
        knowledge_store: Optional[KnowledgeStore] = None,
        classifier: Optional[SecurityClassifier] = None,
        telemetry_store: Optional[TelemetryStore] = None,
        limits: Optional[RouterLimits] = None,
        trust_evidence_provider=None,
    ) -> None:
        self.policy_engine = policy_engine or PolicyEngine()
        self.knowledge_store = knowledge_store
        self.classifier = classifier
        self.telemetry_store = telemetry_store
        self.limits = limits or RouterLimits()
        self._trust_evidence_provider = trust_evidence_provider or (lambda scope: [])
        self._cache: OrderedDict[str, tuple[float, PolicyDecision]] = OrderedDict()

    def _knowledge_version(self) -> int:
        if self.knowledge_store is None:
            return 0
        row = self.knowledge_store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()
        return int(row[0]) if row else 0

    def _cache_key(self, obs: SecurityObservation, kv: int) -> str:
        model_ver = self.classifier.model_version if self.classifier else "none"
        excerpt_hash = hashlib.sha256(obs.features.sanitized_excerpt.encode("utf-8", errors="ignore")).hexdigest()[:16]
        return "|".join(
            [
                self.policy_engine.config.policy_version,
                str(kv),
                model_ver,
                obs.direction.value,
                obs.features.http_method,
                obs.features.canonical_origin,
                obs.features.path_summary,
                ",".join(sorted(obs.features.deterministic_flags)),
                excerpt_hash,
            ]
        )

    def _get_cached(self, key: str, now: float) -> Optional[PolicyDecision]:
        item = self._cache.get(key)
        if item is None:
            return None
        expires_at, decision = item
        if now >= expires_at:
            self._cache.pop(key, None)
            return None
        self._cache.move_to_end(key)
        return decision

    def _put_cached(self, key: str, decision: PolicyDecision, now: float) -> None:
        self._cache[key] = (now + self.limits.cache_ttl_seconds, decision)
        self._cache.move_to_end(key)
        while len(self._cache) > self.limits.max_cache_entries:
            self._cache.popitem(last=False)

    _AMBIGUOUS_CUES = (
        "password",
        "login",
        "verify",
        "urgent",
        "suspended",
        "instruction",
        "ignore",
        "mat khau",
        "xac minh",
        "khan cap",
        "<form",
    )

    def _should_invoke_smart_path(self, obs: SecurityObservation, fast_decision: PolicyDecision) -> bool:
        if fast_decision.decision == Decision.DENY:
            return False
        if obs.requires_semantic_check:
            return True
        if fast_decision.decision == Decision.WARN:
            return True
        if (
            self.classifier is not None
            and obs.features.inspection_status == InspectionStatus.INSPECTED
            and obs.direction == Direction.RESPONSE
        ):
            lower = obs.features.sanitized_excerpt.lower()
            if any(cue in lower for cue in self._AMBIGUOUS_CUES):
                return True
        return False

    def route(
        self,
        observation: SecurityObservation,
        *,
        raw_text_for_scan: Optional[str] = None,
        scope: str = "demo",
        now: Optional[int] = None,
    ) -> RouteResult:
        """Evaluate an observation synchronously through Fast Path or Smart Path."""
        started = time.perf_counter()
        now_ts = int(time.time()) if now is None else int(now)
        kv = self._knowledge_version()
        spans: list[dict] = []

        # 0. Compute current Dynamic Trust snapshot for destination origin
        t_trust0 = time.perf_counter()
        ev_records: list[SecurityEvidence] = list(self._trust_evidence_provider(observation.features.canonical_origin))
        trust_profile = compute_trust(
            observation.features.canonical_origin,
            ev_records,
            now=now_ts,
            knowledge_version=kv,
        )
        spans.append({"stage": "trust_lookup", "status": "executed", "duration_ms": round((time.perf_counter() - t_trust0) * 1000.0, 3)})

        # 1. Exact/version-aware cache lookup (only when no raw_text_for_scan secret override risk)
        ckey = self._cache_key(observation, kv)
        if raw_text_for_scan is None:
            cached = self._get_cached(ckey, time.monotonic())
            if cached is not None:
                total_ms = (time.perf_counter() - started) * 1000.0
                spans.append({"stage": "cache_lookup", "status": "executed", "duration_ms": round(total_ms, 3)})
                if self.telemetry_store is not None and hasattr(self.telemetry_store, "record_trace"):
                    self.telemetry_store.record_trace(
                        trace_id=f"{observation.flow_id}:{observation.direction.value}",
                        flow_id=observation.flow_id,
                        canonical_host=observation.features.canonical_host,
                        direction=observation.direction.value,
                        path_taken="cache",
                        decision=cached.decision.value,
                        total_ms=total_ms,
                        spans=spans,
                        reason_codes=list(cached.reason_codes),
                        evidence_ids=list(cached.evidence_ids),
                        model_version=cached.model_version,
                        policy_version=cached.policy_version,
                        knowledge_version=kv,
                    )
                return RouteResult(
                    decision=cached,
                    path_taken="cache",
                    trust_profile=trust_profile,
                    cache_hit=True,
                    model_invoked=False,
                    latency_ms=total_ms,
                )

        # 2. Fast Path: deterministic PolicyEngine + exact KnowledgeStore matches
        exact_ev_ids: list[str] = []
        retrieval_res: Optional[RetrievalResult] = None
        t_ex0 = time.perf_counter()
        if self.knowledge_store is not None and observation.exact_keys:
            raw_exact = self.knowledge_store.search(
                query="",
                keys=observation.exact_keys,
                scope=scope,
                mode="exact",
                top_k=self.limits.max_retrieval_top_k,
                now=now_ts,
            )
            exact_ev_ids = [m["id"] for m in raw_exact.get("direct_matches", [])]
            if exact_ev_ids and trust_profile.status != TrustStatus.OVERRIDDEN_MALICIOUS:
                # Verified exact threat indicator in knowledge base forces high concern / deny floor
                for hit in raw_exact.get("hits", []):
                    if "threat:" in " ".join(hit.get("exact_keys", [])) or "malicious" in hit.get("text", "").lower():
                        trust_profile.status = TrustStatus.OVERRIDDEN_MALICIOUS
                        trust_profile.override_active = True
            spans.append({"stage": "exact_retrieval", "status": "executed", "duration_ms": round((time.perf_counter() - t_ex0) * 1000.0, 3)})
        else:
            spans.append({"stage": "exact_retrieval", "status": "skipped", "duration_ms": 0.0})

        t_pol0 = time.perf_counter()
        fast_decision = self.policy_engine.evaluate(
            observation,
            raw_text_for_scan=raw_text_for_scan,
            trust_profile=trust_profile,
            evidence_ids=exact_ev_ids,
            knowledge_version=kv,
        )
        spans.append({"stage": "deterministic_policy", "status": "executed", "duration_ms": round((time.perf_counter() - t_pol0) * 1000.0, 3)})

        # 3. Smart Path: selective Hybrid GraphRAG + Qwen SecurityClassifier
        assessment: Optional[SecurityAssessment] = None
        model_invoked = False
        final_decision = fast_decision
        path_taken = "fast"

        if self._should_invoke_smart_path(observation, fast_decision):
            path_taken = "smart"
            t_ret0 = time.perf_counter()
            if self.knowledge_store is not None:
                raw_ret = self.knowledge_store.search(
                    query=observation.features.sanitized_excerpt[:512],
                    keys=observation.exact_keys,
                    scope=scope,
                    mode="hybrid_graph",
                    top_k=self.limits.max_retrieval_top_k,
                    now=now_ts,
                    max_nodes=self.limits.max_graph_nodes,
                )
                retrieval_res = RetrievalResult.model_validate(raw_ret)
                spans.append({"stage": "hybrid_graph_retrieval", "status": "executed", "duration_ms": round((time.perf_counter() - t_ret0) * 1000.0, 3)})
            else:
                retrieval_res = RetrievalResult(semantic_status="unavailable", version=kv)
                spans.append({"stage": "hybrid_graph_retrieval", "status": "unavailable", "duration_ms": 0.0})

            if self.classifier is not None:
                model_invoked = True
                t_q0 = time.perf_counter()
                assessment = self.classifier.classify(observation, retrieval_res, now=now_ts)
                spans.append({"stage": "qwen_inference", "status": "executed", "duration_ms": round((time.perf_counter() - t_q0) * 1000.0, 3)})
                retrieved_ids = list(dict.fromkeys(exact_ev_ids + [h.id for h in retrieval_res.hits]))
                t_sp0 = time.perf_counter()
                final_decision = self.policy_engine.evaluate(
                    observation,
                    raw_text_for_scan=raw_text_for_scan,
                    trust_profile=trust_profile,
                    assessment=assessment,
                    evidence_ids=retrieved_ids,
                    knowledge_version=kv,
                )
                spans.append({"stage": "smart_policy_eval", "status": "executed", "duration_ms": round((time.perf_counter() - t_sp0) * 1000.0, 3)})
                if (
                    observation.requires_semantic_check
                    and assessment.assessment.value == "UNKNOWN"
                    and final_decision.decision == Decision.ALLOW
                    and self.policy_engine.config.fail_closed_on_error
                ):
                    final_decision = PolicyDecision(
                        decision=Decision.WARN,
                        direction=observation.direction,
                        categories=final_decision.categories or [SecurityCategory.UNKNOWN],
                        reason_codes=list(dict.fromkeys(final_decision.reason_codes + [assessment.reason_code, "CLASSIFIER_ABSTAIN_HOLD"])),
                        matched_rule_ids=final_decision.matched_rule_ids,
                        evidence_ids=final_decision.evidence_ids,
                        inspection_coverage=observation.features.inspection_status,
                        policy_version=self.policy_engine.config.policy_version,
                        knowledge_version=kv,
                        model_version=assessment.model_version,
                        requires_hold=True,
                        safe_resolution="Mandatory semantic check abstained (UNKNOWN); flow held per fail-closed policy.",
                    )
            elif observation.requires_semantic_check and self.policy_engine.config.fail_closed_on_error:
                # Mandatory semantic check requested but classifier unavailable -> WARN hold
                final_decision = PolicyDecision(
                    decision=Decision.WARN,
                    direction=observation.direction,
                    categories=[SecurityCategory.UNKNOWN],
                    reason_codes=list(dict.fromkeys(fast_decision.reason_codes + ["CLASSIFIER_UNAVAILABLE_HOLD"])),
                    matched_rule_ids=fast_decision.matched_rule_ids,
                    evidence_ids=fast_decision.evidence_ids,
                    inspection_coverage=observation.features.inspection_status,
                    policy_version=self.policy_engine.config.policy_version,
                    knowledge_version=kv,
                    model_version="none",
                    requires_hold=True,
                    safe_resolution="Local semantic classifier unavailable; flow held per fail-closed policy.",
                )

        if raw_text_for_scan is None:
            self._put_cached(ckey, final_decision, time.monotonic())

        latency_ms = (time.perf_counter() - started) * 1000.0

        # 4. Background / Audit Path: persist sanitized ExecutionReceipt if TelemetryStore configured
        if self.telemetry_store is not None:
            outcome = self._map_outcome(final_decision)
            receipt = ExecutionReceipt(
                receipt_id=f"{observation.flow_id}:{observation.direction.value}",
                flow_id=observation.flow_id,
                direction=observation.direction,
                canonical_host=observation.features.canonical_host,
                http_method=observation.features.http_method,
                decision=final_decision.decision,
                execution_outcome=outcome,
                inspection_coverage=final_decision.inspection_coverage,
                reason_codes=final_decision.reason_codes,
                evidence_ids=final_decision.evidence_ids,
                policy_version=final_decision.policy_version,
                knowledge_version=kv,
                model_version=final_decision.model_version,
            )
            self.telemetry_store.record_receipt(receipt)
            if hasattr(self.telemetry_store, "record_trace"):
                trace_id = f"{observation.flow_id}:{observation.direction.value}"
                self.telemetry_store.record_trace(
                    trace_id=trace_id,
                    flow_id=observation.flow_id,
                    canonical_host=observation.features.canonical_host,
                    direction=observation.direction.value,
                    path_taken=path_taken,
                    decision=final_decision.decision.value,
                    total_ms=latency_ms,
                    spans=spans,
                    reason_codes=list(final_decision.reason_codes),
                    evidence_ids=list(final_decision.evidence_ids),
                    model_version=final_decision.model_version,
                    policy_version=final_decision.policy_version,
                    knowledge_version=kv,
                )
                self.telemetry_store.record_log(
                    log_id=f"log-{trace_id}",
                    level="WARN" if final_decision.decision in (Decision.DENY, Decision.WARN) else "INFO",
                    service="router",
                    correlation_id=observation.flow_id,
                    message=f"{observation.direction.value} {observation.features.http_method} {observation.features.canonical_host} -> {final_decision.decision.value} ({path_taken})",
                    fields={
                        "path": path_taken,
                        "decision": final_decision.decision.value,
                        "reason_codes": final_decision.reason_codes,
                        "model_invoked": model_invoked,
                        "latency_ms": round(latency_ms, 2),
                    },
                )

        return RouteResult(
            decision=final_decision,
            path_taken=path_taken,
            trust_profile=trust_profile,
            retrieval=retrieval_res,
            assessment=assessment,
            cache_hit=False,
            model_invoked=model_invoked,
            latency_ms=latency_ms,
        )

    @staticmethod
    def _map_outcome(decision: PolicyDecision) -> ExecutionOutcome:
        if decision.direction == Direction.REQUEST:
            if decision.decision == Decision.DENY:
                return ExecutionOutcome.BLOCKED_BEFORE_UPSTREAM
            if decision.decision == Decision.WARN:
                return ExecutionOutcome.HELD_WARN
            return ExecutionOutcome.FORWARDED
        if decision.decision in (Decision.DENY, Decision.WARN):
            return ExecutionOutcome.WITHHELD_FROM_CLIENT
        return ExecutionOutcome.DELIVERED_TO_CLIENT
