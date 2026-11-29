"""Frozen shared contracts for MIRA (Milestone M01).

All planes (Data, Intelligence, Knowledge, Control, Infrastructure) communicate
through these typed Pydantic v2 models and stable enums.

Rules:
- Model output (SecurityAssessment) never grants permissions.
- WARN holds or rejects the protected flow; it must never silently become ALLOW.
- Request and response execution states are tracked separately.
- Raw credentials, cookies, Authorization headers, private prompts, and full
  traffic payloads must never appear in persisted Telemetry / SecurityEvent /
  ExecutionReceipt records.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class Decision(str, Enum):
    ALLOW = "ALLOW"
    WARN = "WARN"
    DENY = "DENY"


class InspectionStatus(str, Enum):
    INSPECTED = "INSPECTED"
    PARTIALLY_INSPECTED = "PARTIALLY_INSPECTED"
    METADATA_ONLY = "METADATA_ONLY"
    NOT_INSPECTED = "NOT_INSPECTED"
    UNSUPPORTED = "UNSUPPORTED"


class AssessmentLabel(str, Enum):
    BENIGN = "BENIGN"
    SUSPICIOUS = "SUSPICIOUS"
    UNKNOWN = "UNKNOWN"


class SecurityCategory(str, Enum):
    PHISHING = "PHISHING"
    PROMPT_INJECTION = "PROMPT_INJECTION"
    SECRET_EXPOSURE = "SECRET_EXPOSURE"
    SENSITIVE_DATA_TRANSFER = "SENSITIVE_DATA_TRANSFER"
    UNAUTHORIZED_DESTINATION = "UNAUTHORIZED_DESTINATION"
    MALICIOUS_INDICATOR = "MALICIOUS_INDICATOR"
    SUSPICIOUS_CONTENT = "SUSPICIOUS_CONTENT"
    UNKNOWN = "UNKNOWN"


class Direction(str, Enum):
    REQUEST = "REQUEST"
    RESPONSE = "RESPONSE"


class ExecutionOutcome(str, Enum):
    FORWARDED = "FORWARDED"
    BLOCKED_BEFORE_UPSTREAM = "BLOCKED_BEFORE_UPSTREAM"
    HELD_WARN = "HELD_WARN"
    DELIVERED_TO_CLIENT = "DELIVERED_TO_CLIENT"
    WITHHELD_FROM_CLIENT = "WITHHELD_FROM_CLIENT"
    ERROR_FAIL_CLOSED = "ERROR_FAIL_CLOSED"
    PASSTHROUGH_UNSUPPORTED = "PASSTHROUGH_UNSUPPORTED"


class TrustStatus(str, Enum):
    UNKNOWN = "UNKNOWN"
    STALE = "STALE"
    HIGH_CONCERN = "HIGH_CONCERN"
    REVIEW = "REVIEW"
    HIGHER_OBSERVED_TRUST = "HIGHER_OBSERVED_TRUST"
    OVERRIDDEN_MALICIOUS = "OVERRIDDEN_MALICIOUS"


class RetrievalMode(str, Enum):
    EXACT = "exact"
    LEXICAL = "lexical"
    SEMANTIC = "semantic"
    HYBRID = "hybrid"
    GRAPH = "graph"
    HYBRID_GRAPH = "hybrid_graph"
    ADAPTIVE = "adaptive"


class TrafficFeatures(BaseModel):
    """Sanitized features extracted from an HTTP(S) request or response."""

    model_config = ConfigDict(extra="forbid")

    flow_id: str
    direction: Direction
    http_method: str
    scheme: str
    canonical_host: str
    port: int
    path_summary: str = Field(
        default="/",
        description="Path without sensitive query parameter values.",
    )
    canonical_origin: str
    content_type: str = ""
    status_code: Optional[int] = None
    payload_bytes: int = 0
    is_compressed: bool = False
    is_chunked: bool = False
    is_streaming: bool = False
    is_binary: bool = False
    redirect_target_host: Optional[str] = None
    deterministic_flags: list[str] = Field(default_factory=list)
    sanitized_excerpt: str = Field(
        default="",
        max_length=2048,
        description="In-memory redacted excerpt for smart-path inspection only; never persisted.",
    )
    inspection_status: InspectionStatus = InspectionStatus.NOT_INSPECTED
    timing_ms: float = 0.0


class TrafficFlow(BaseModel):
    """Primary bidirectional flow contract tracking request and response states separately."""

    model_config = ConfigDict(extra="forbid")

    flow_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    canonical_host: str
    canonical_origin: str
    http_method: str
    content_type: str = ""
    status_code: Optional[int] = None

    # Request lifecycle flags
    request_observed: bool = False
    request_inspected: bool = False
    request_forwarded: bool = False
    request_blocked: bool = False
    request_bytes_observed: int = 0
    request_bytes_forwarded: int = 0

    # Response lifecycle flags
    response_observed: bool = False
    response_inspected: bool = False
    response_delivered: bool = False
    response_withheld: bool = False
    response_bytes_observed: int = 0
    response_bytes_delivered: int = 0

    # Inspection, policy, and version metadata
    inspection_coverage: InspectionStatus = InspectionStatus.NOT_INSPECTED
    request_decision: Optional[Decision] = None
    response_decision: Optional[Decision] = None
    decision_reason: str = ""
    reason_codes: list[str] = Field(default_factory=list)
    policy_version: str = "0.1.0"
    knowledge_version: int = 0
    model_version: str = "none"
    execution_outcome: ExecutionOutcome = ExecutionOutcome.ERROR_FAIL_CLOSED
    model_invoked: bool = False
    cache_hit: bool = False
    latency_ms: float = 0.0


class SecurityObservation(BaseModel):
    """Sanitized transient observation passed into intelligence/policy evaluation."""

    model_config = ConfigDict(extra="forbid")

    flow_id: str
    direction: Direction
    features: TrafficFeatures
    exact_keys: list[str] = Field(default_factory=list)
    matched_rule_ids: list[str] = Field(default_factory=list)
    categories: list[SecurityCategory] = Field(default_factory=list)
    requires_body_inspection: bool = False
    requires_semantic_check: bool = False


class SecurityEvidence(BaseModel):
    """Verified or reviewed security evidence record in the Knowledge Graph."""

    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    source: str
    source_reference: str = ""
    scope: str = "*"
    observed_at: int
    expires_at: int
    verification_state: Literal["verified", "unverified", "revoked"] = "verified"
    knowledge_version: int = 0
    normalized_fact: str
    signed_value: float = Field(default=0.0, ge=-1.0, le=1.0)
    reliability: float = Field(default=0.8, ge=0.0, le=1.0)
    severity_weight: float = Field(default=1.0, ge=0.0, le=10.0)


class RetrievalQuery(BaseModel):
    """Query contract for the Hybrid GraphRAG retrieval engine."""

    model_config = ConfigDict(extra="forbid")

    query: str = ""
    keys: list[str] = Field(default_factory=list)
    scope: str = "default"
    mode: RetrievalMode = RetrievalMode.HYBRID_GRAPH
    top_k: int = Field(default=5, ge=1, le=50)
    hops: int = Field(default=2, ge=0, le=2)
    max_nodes: int = Field(default=20, ge=1, le=100)
    min_cosine: float = Field(default=0.0, ge=-1.0, le=1.0)


class RetrievalHit(BaseModel):
    """Single evidence hit returned by RetrievalResult."""

    model_config = ConfigDict(extra="forbid")

    id: str
    scope: str
    text: str
    source: str
    observed_at: int
    expires_at: int
    channels: list[str] = Field(default_factory=list)
    exact_keys: list[str] = Field(default_factory=list)
    graph_path: list[dict] = Field(default_factory=list)
    rank_score: float = 0.0


class RetrievalResult(BaseModel):
    """Output contract of the Hybrid GraphRAG retrieval engine."""

    model_config = ConfigDict(extra="forbid")

    hits: list[RetrievalHit] = Field(default_factory=list)
    direct_matches: list[dict] = Field(default_factory=list)
    requested_mode: Optional[str] = None
    effective_mode: Optional[str] = None
    semantic_status: str = "unavailable"
    embedding_backend: Optional[str] = None
    model_revision: Optional[str] = None
    embedding_invoked: bool = False
    graph_expanded: bool = False
    graph_truncated: bool = False
    degraded_reason: Optional[str] = None
    version: Optional[int] = None
    latency_ms: float = 0.0


class TrustProfile(BaseModel):
    """Dynamic Trust Score profile for a destination scope (heuristic, not safety probability)."""

    model_config = ConfigDict(extra="forbid")

    scope: str
    trust_score: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    evidence_coverage: float = Field(default=0.0, ge=0.0, le=1.0)
    status: TrustStatus = TrustStatus.UNKNOWN
    last_verified: Optional[int] = None
    expires_at: Optional[int] = None
    evidence_ids: list[str] = Field(default_factory=list)
    knowledge_version: int = 0
    change_reason: str = "insufficient_evidence"
    override_active: bool = False


class SecurityAssessment(BaseModel):
    """Structured output from Qwen3.5-0.8B semantic classifier. Advisory only."""

    model_config = ConfigDict(extra="forbid")

    risk: SecurityCategory = SecurityCategory.UNKNOWN
    assessment: AssessmentLabel = AssessmentLabel.UNKNOWN
    evidence_ids: list[str] = Field(default_factory=list)
    reason_code: str = "ABSTAIN_INSUFFICIENT_EVIDENCE"
    model_version: str = "none"
    prompt_version: str = "none"
    latency_ms: float = 0.0
    valid_schema: bool = True


class PolicyDecision(BaseModel):
    """Authoritative deterministic policy outcome. Model cannot override or grant ALLOW."""

    model_config = ConfigDict(extra="forbid")

    decision: Decision
    direction: Direction
    categories: list[SecurityCategory] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    matched_rule_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    inspection_coverage: InspectionStatus = InspectionStatus.NOT_INSPECTED
    policy_version: str = "0.1.0"
    knowledge_version: int = 0
    model_version: str = "none"
    requires_hold: bool = False
    safe_resolution: str = ""

    def effective_blocks_flow(self) -> bool:
        """WARN and DENY both prevent unapproved flow continuation."""
        return self.decision in (Decision.DENY, Decision.WARN)


class ExecutionReceipt(BaseModel):
    """Immutable sanitized audit receipt for a request or response decision."""

    model_config = ConfigDict(extra="forbid")

    receipt_id: str
    flow_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    direction: Direction
    canonical_host: str
    http_method: str
    decision: Decision
    execution_outcome: ExecutionOutcome
    inspection_coverage: InspectionStatus
    reason_codes: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    policy_version: str
    knowledge_version: int
    model_version: str


class SecurityEvent(BaseModel):
    """Sanitized event record for dashboard investigation and SQLite persistence."""

    model_config = ConfigDict(extra="forbid")

    event_id: str
    flow_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    canonical_host: str
    http_method: str
    content_type: str = ""
    status_code: Optional[int] = None
    request_decision: Optional[Decision] = None
    response_decision: Optional[Decision] = None
    execution_outcome: ExecutionOutcome
    inspection_coverage: InspectionStatus
    categories: list[SecurityCategory] = Field(default_factory=list)
    reason_codes: list[str] = Field(default_factory=list)
    matched_rule_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    model_invoked: bool = False
    model_version: str = "none"
    cache_hit: bool = False
    latency_ms: float = 0.0
    safe_resolution: str = ""


class ResourceMetrics(BaseModel):
    """Runtime resource and throughput telemetry."""

    model_config = ConfigDict(extra="forbid")

    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    active_flows: int = 0
    queue_depth: int = 0
    cpu_percent: float = 0.0
    ram_mb: float = 0.0
    db_size_bytes: int = 0
    wal_size_bytes: int = 0
    observed_flows: int = 0
    forwarded_requests: int = 0
    blocked_requests: int = 0
    delivered_responses: int = 0
    withheld_responses: int = 0
    warn_count: int = 0
    unsupported_count: int = 0
    model_invocations: int = 0
    model_failures: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    dropped_telemetry: int = 0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0


# ---------------------------------------------------------------------------
# Phase 6A — Unified Domain & Software Intelligence Contracts
# ---------------------------------------------------------------------------


class VulnerabilityStatus(str, Enum):
    CONFIRMED_AFFECTED = "CONFIRMED_AFFECTED"
    CONFIRMED_NOT_AFFECTED = "CONFIRMED_NOT_AFFECTED"
    UNKNOWN_VERSION = "UNKNOWN_VERSION"
    UNKNOWN_APPLICABILITY = "UNKNOWN_APPLICABILITY"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class DownloadFeatures(BaseModel):
    """Metadata extracted from a software download HTTP(S) flow (U05).

    Declared metadata is kept distinct from verified identity/integrity.
    """

    model_config = ConfigDict(extra="forbid")

    is_download: bool = False
    filename: str = ""
    mime_type: str = ""
    content_disposition: str = ""
    redirect_chain: list[str] = Field(default_factory=list)
    declared_product: str = ""
    declared_version: str = ""
    artifact_sha256: Optional[str] = None
    package_ecosystem: str = ""
    purl: str = ""


class EntityResolutionResult(BaseModel):
    """Deterministic-first domain-to-software entity resolution (U06)."""

    model_config = ConfigDict(extra="forbid")

    canonical_host: str
    canonical_url: str = ""
    software_id: Optional[str] = None
    software_name: str = "UNKNOWN"
    resolved_version: str = "UNKNOWN"
    publisher: str = "UNKNOWN"
    official_source: bool = False
    identity_verified: bool = False
    resolution_method: Literal["exact", "lexical_candidate", "semantic_candidate", "unknown"] = "unknown"
    candidate_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class VulnerabilityAssessment(BaseModel):
    """Version-aware vulnerability applicability (U07).

    CVSS, EPSS, and KEV are distinct signals and are never averaged into safety probability.
    """

    model_config = ConfigDict(extra="forbid")

    software_id: str
    version: str = "UNKNOWN"
    status: VulnerabilityStatus = VulnerabilityStatus.INSUFFICIENT_EVIDENCE
    cve_ids: list[str] = Field(default_factory=list)
    cvss_score: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    epss_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    in_kev: bool = False
    fixed_versions: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class SoftwareTrustBreakdown(BaseModel):
    """Strictly separate trust and authorization dimensions (U08)."""

    model_config = ConfigDict(extra="forbid")

    domain_trust: TrustProfile
    software_version_trust: TrustProfile
    artifact_integrity: Literal["VERIFIED", "UNVERIFIED", "MISMATCH", "UNKNOWN"] = "UNKNOWN"
    action_authorized: bool = False
    decision: Decision = Decision.WARN
    policy_reasons: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Phase 6B — Temporal & Adaptive Security Intelligence Contracts
# ---------------------------------------------------------------------------


class SufficiencyStatus(str, Enum):
    SUFFICIENT = "SUFFICIENT"
    PARTIAL = "PARTIAL"
    CONFLICTING = "CONFLICTING"
    UNKNOWN = "UNKNOWN"


class SufficiencyResult(BaseModel):
    """Deterministic task-specific evidence sufficiency evaluation (T02)."""

    model_config = ConfigDict(extra="forbid")

    query_class: str
    status: SufficiencyStatus = SufficiencyStatus.UNKNOWN
    missing_fields: list[str] = Field(default_factory=list)
    conflicting_evidence_ids: list[str] = Field(default_factory=list)
    requires_more_retrieval: bool = False
    requires_hold: bool = False
    reason: str = ""


class AdaptiveRetrievalTelemetry(BaseModel):
    """Telemetry emitted by Graph-first Adaptive Retrieval (T01)."""

    model_config = ConfigDict(extra="forbid")

    selected_path: str
    exact_count: int = 0
    graph_count: int = 0
    bm25_invoked: bool = False
    semantic_invoked: bool = False
    sufficiency_status: SufficiencyStatus = SufficiencyStatus.UNKNOWN
    latency_ms: float = 0.0
    cache_hit: bool = False
    knowledge_version: int = 0


class SessionContext(BaseModel):
    """Verified or isolated session context (T04). Never derived from IP alone."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    client_id: str = "UNKNOWN"
    agent_id: str = "UNKNOWN"
    identity_assurance: Literal["VERIFIED", "CONTROLLED", "UNVERIFIED", "MISSING"] = "MISSING"
    created_at: int
    expires_at: int
    is_verified: bool = False


class ObservationEvent(BaseModel):
    """Sanitized bounded event in the Temporal Observation Graph (T03). No raw payloads."""

    model_config = ConfigDict(extra="forbid")

    event_id: str
    flow_id: str
    session_id: str
    node_type: Literal[
        "REQUEST", "RESPONSE", "DESTINATION", "DOWNLOAD", "UPLOAD",
        "FINDING", "DECISION", "SESSION", "TASK", "INCIDENT_CANDIDATE",
    ]
    canonical_host: str
    direction: Optional[Direction] = None
    decision: Optional[Decision] = None
    reason_codes: list[str] = Field(default_factory=list)
    indicator_keys: list[str] = Field(default_factory=list)
    observed_at: int
    expires_at: int


class TemporalSignal(BaseModel):
    """Lightweight temporal sequence risk signal (T05). Risk signal only, never proof."""

    model_config = ConfigDict(extra="forbid")

    pattern_id: str
    session_id: str
    severity: Literal["LOW", "MEDIUM", "HIGH"] = "MEDIUM"
    evidence_flow_ids: list[str] = Field(default_factory=list)
    summary: str
    observed_at: int
    expires_at: int


class ContextualTrustProfile(BaseModel):
    """Multi-dimensional Contextual Trust (T07). Never collapsed into an unconditional allow."""

    model_config = ConfigDict(extra="forbid")

    scope: str
    destination_trust: TrustProfile
    software_version_trust: Optional[TrustProfile] = None
    artifact_integrity: Literal["VERIFIED", "UNVERIFIED", "MISMATCH", "UNKNOWN"] = "UNKNOWN"
    identity_assurance: Literal["VERIFIED", "CONTROLLED", "UNVERIFIED", "MISSING"] = "MISSING"
    evidence_coverage: float = Field(default=0.0, ge=0.0, le=1.0)
    current_action_risk: AssessmentLabel = AssessmentLabel.UNKNOWN
    temporal_risk_signals: list[TemporalSignal] = Field(default_factory=list)
    action_authorized: bool = False
    change_reasons: list[str] = Field(default_factory=list)


class SecurityCase(BaseModel):
    """Grouped Security Inbox case and incident timeline (T08)."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    session_scope: str
    destination_scope: str
    flow_ids: list[str] = Field(default_factory=list)
    timeline: list[dict] = Field(default_factory=list)
    verified_evidence_ids: list[str] = Field(default_factory=list)
    findings: list[str] = Field(default_factory=list)
    execution_outcomes: list[ExecutionOutcome] = Field(default_factory=list)
    policy_version: str = "0.1.0"
    trust_context: str = "UNKNOWN"
    epistemic_label: Literal[
        "OBSERVATION", "SUSPICION", "POLICY_VIOLATION", "VERIFIED_EVIDENCE", "CONFIRMED_INCIDENT"
    ] = "OBSERVATION"
    review_status: Literal["pending-review", "resolved", "rejected", "unknown"] = "pending-review"
    safe_next_step: str = ""


class PolicySimDiff(BaseModel):
    """Shadow policy comparison result (T09). Never alters active enforcement."""

    model_config = ConfigDict(extra="forbid")

    flow_id: str
    canonical_host: str
    software_id: Optional[str] = None
    current_decision: Optional[Decision] = None
    candidate_decision: Optional[Decision] = None
    change_type: Literal[
        "UNCHANGED", "NEWLY_DENIED", "NEWLY_HELD", "NEWLY_ALLOWED", "UNKNOWN"
    ] = "UNKNOWN"
    missing_features: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Phase 7: Intent-aware Agent Security & Governance Contracts
# ---------------------------------------------------------------------------


class TaskLifecycleState(str, Enum):
    """Explicit lifecycle state for an agent task (A10)."""

    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class DataClass(str, Enum):
    """Information flow sensitivity classification (A06)."""

    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    SECRET = "SECRET"
    UNKNOWN = "UNKNOWN"


class IntentAlignmentLabel(str, Enum):
    """Advisory intent-consistency assessment from Qwen3.5-0.8B (A03)."""

    CONSISTENT = "CONSISTENT"
    INCONSISTENT = "INCONSISTENT"
    UNKNOWN = "UNKNOWN"


class AgentPrincipal(BaseModel):
    """Registered AI agent principal identity (A01). Never stores raw secrets."""

    model_config = ConfigDict(extra="forbid")

    agent_id: str
    display_name: str = ""
    principal_type: Literal["AGENT", "SERVICE", "SUBAGENT"] = "AGENT"
    runtime_origin: str = "local"
    key_id: str = ""
    trust_tier: Literal["UNTRUSTED", "RESTRICTED", "STANDARD", "PRIVILEGED"] = "RESTRICTED"
    status: Literal["ACTIVE", "SUSPENDED", "REVOKED"] = "ACTIVE"
    created_at: int = 0
    metadata: dict[str, str] = Field(default_factory=dict)


class ResourceBudget(BaseModel):
    """Hard resource bounds for a task manifest (A05)."""

    model_config = ConfigDict(extra="forbid")

    max_requests: int = 50
    max_bytes_out: int = 1_048_576
    max_bytes_in: int = 10_485_760
    max_external_calls: int = 20
    max_writes: int = 10
    max_tool_calls: int = 30
    max_duration_seconds: int = 900


class BudgetUsage(BaseModel):
    """Observed + reserved resource consumption for a task (A05)."""

    model_config = ConfigDict(extra="forbid")

    task_id: str
    requests_used: int = 0
    bytes_out_used: int = 0
    bytes_in_used: int = 0
    external_calls_used: int = 0
    writes_used: int = 0
    tool_calls_used: int = 0
    reserved_requests: int = 0
    reserved_bytes_out: int = 0
    updated_at: int = 0


class BudgetReservation(BaseModel):
    """Atomic pre-execution budget reservation record (A05)."""

    model_config = ConfigDict(extra="forbid")

    reservation_id: str
    task_id: str
    agent_id: str
    requests: int = 1
    bytes_out: int = 0
    external_calls: int = 0
    writes: int = 0
    tool_calls: int = 0
    status: Literal["RESERVED", "COMMITTED", "RELEASED", "DENIED"] = "RESERVED"
    reason_code: str = ""
    created_at: int = 0


class TaskManifest(BaseModel):
    """Versioned, signed task-scoped authorization manifest (A02/A10)."""

    model_config = ConfigDict(extra="forbid")

    manifest_id: str
    manifest_version: str = "1.0"
    task_id: str
    agent_id: str
    owner_id: str
    parent_task_id: Optional[str] = None
    delegation_depth: int = 0
    objective_summary: str
    allowed_domains: list[str] = Field(default_factory=list)
    allowed_origins: list[str] = Field(default_factory=list)
    allowed_methods: list[str] = Field(default_factory=lambda: ["GET"])
    allowed_tools: list[str] = Field(default_factory=list)
    allowed_actions: list[str] = Field(default_factory=lambda: ["read"])
    max_data_class: DataClass = DataClass.INTERNAL
    budget: ResourceBudget = Field(default_factory=ResourceBudget)
    issued_at: int = 0
    expires_at: int = 0
    state: TaskLifecycleState = TaskLifecycleState.CREATED
    signature_alg: str = "HMAC-SHA256"
    signature: str = ""
    metadata: dict[str, str] = Field(default_factory=dict)


class IntentAssessment(BaseModel):
    """Advisory Qwen3.5-0.8B task-intent alignment output (A03). Never grants permission."""

    model_config = ConfigDict(extra="forbid")

    task_id: str
    agent_id: str
    flow_id: str = ""
    alignment: IntentAlignmentLabel = IntentAlignmentLabel.UNKNOWN
    confidence: float = 0.0
    evidence_summary: str = ""
    mismatched_fields: list[str] = Field(default_factory=list)
    model_id: str = "Qwen3.5-0.8B"
    latency_ms: float = 0.0
    advisory_only: Literal[True] = True


class ToolActionRequest(BaseModel):
    """Controlled agent/MCP tool action request evaluated by MIRA (A08)."""

    model_config = ConfigDict(extra="forbid")

    request_id: str
    agent_id: str
    task_id: str
    session_id: str = ""
    tool_name: str
    action: str = "invoke"
    target_host: str = ""
    target_path: str = "/"
    http_method: str = "POST"
    data_class: DataClass = DataClass.UNKNOWN
    estimated_bytes_out: int = 0
    is_write: bool = False
    is_external: bool = False
    parameters_summary: dict[str, str] = Field(default_factory=dict)


class ToolActionReceipt(BaseModel):
    """Verifiable receipt for an evaluated agent/MCP tool action (A08)."""

    model_config = ConfigDict(extra="forbid")

    receipt_id: str
    request_id: str
    task_id: str
    agent_id: str
    tool_name: str
    decision: Decision
    executed: bool = False
    blocked: bool = False
    reason_codes: list[str] = Field(default_factory=list)
    data_class: DataClass = DataClass.UNKNOWN
    budget_reservation_id: str = ""
    timestamp: int = 0


# ---------------------------------------------------------------------------
# Phase 8: Continuous Security Knowledge Ecosystem Contracts (K00-K11)
# ---------------------------------------------------------------------------


class PackVisibility(str, Enum):
    """Visibility and isolation scope for knowledge packs (K02)."""

    PUBLIC = "public"
    PRIVATE = "private"
    LOCAL_ONLY = "local-only"


class PackStatus(str, Enum):
    """Lifecycle status for imported knowledge packs (K03)."""

    STAGED = "STAGED"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    REJECTED = "REJECTED"


class ExposureClassification(str, Enum):
    """Continuous exposure applicability classification (K07)."""

    CONFIRMED_APPLICABLE = "CONFIRMED_APPLICABLE"
    POTENTIALLY_APPLICABLE = "POTENTIALLY_APPLICABLE"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"


class FeedbackType(str, Enum):
    """Structured security feedback categories (K09)."""

    FALSE_POSITIVE = "FALSE_POSITIVE"
    MISSED_RISK = "MISSED_RISK"
    INCORRECT_ENTITY = "INCORRECT_ENTITY"
    INCORRECT_VERSION = "INCORRECT_VERSION"
    STALE_EVIDENCE = "STALE_EVIDENCE"
    INCORRECT_POLICY_SCOPE = "INCORRECT_POLICY_SCOPE"
    INCORRECT_REMEDIATION = "INCORRECT_REMEDIATION"
    KNOWLEDGE_CONFLICT = "KNOWLEDGE_CONFLICT"


class FeedbackState(str, Enum):
    """Review workflow states for security feedback (K09)."""

    SUBMITTED = "SUBMITTED"
    PENDING_REVIEW = "PENDING_REVIEW"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


class KnowledgeSourceSpec(BaseModel):
    """Versioned metadata for an intelligence source in the registry (K01)."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    source_type: str
    official_endpoint: str
    auth_required: bool = False
    license: str
    redistribution_rights: str = "restricted"
    supported_entity_types: list[str] = Field(default_factory=list)
    refresh_interval_seconds: int = 3600
    freshness_ttl_seconds: int = 86400
    verification_method: str = "tls+checksum"
    authority_weight: float = 0.5
    applicability_semantics: str = "explicit"
    schema_version: int = 1
    last_success_at: Optional[int] = None
    failure_state: Optional[str] = None


class KnowledgePackManifest(BaseModel):
    """Standardized versioned knowledge pack manifest (K02). Data only, never executable."""

    model_config = ConfigDict(extra="forbid")

    pack_id: str
    version: str
    schema_version: int = 1
    publisher: str
    visibility: PackVisibility = PackVisibility.PUBLIC
    license: str
    created_at: str
    expires_at: str
    dependencies: list[str] = Field(default_factory=list)
    supported_entity_types: list[str] = Field(default_factory=list)
    revoked: bool = False
    signature_alg: str = "Ed25519"


class PackLifecycleRecord(BaseModel):
    """Tracked lifecycle record for an imported knowledge pack (K03)."""

    model_config = ConfigDict(extra="forbid")

    pack_id: str
    version: str
    publisher: str
    visibility: PackVisibility = PackVisibility.PUBLIC
    status: PackStatus = PackStatus.STAGED
    signature_verified: bool = False
    activated_at: Optional[int] = None
    expires_at: Optional[int] = None
    revoked_reason: str = ""
    policy_activated: Literal[False] = False


class ExposureFinding(BaseModel):
    """Continuous exposure analysis finding (K07). Never retains raw payloads."""

    model_config = ConfigDict(extra="forbid")

    finding_id: str
    evidence_id: str
    entity_id: str
    resource_id: str = ""
    classification: ExposureClassification = ExposureClassification.UNKNOWN
    observed_history_count: int = 0
    installed_confirmed: bool = False
    trust_reassessed: bool = False
    recommended_mitigation: str = ""
    created_at: int = 0


class TrustChangeEvent(BaseModel):
    """Selective event-driven trust reassessment audit record (K08)."""

    model_config = ConfigDict(extra="forbid")

    event_id: str
    scope: str
    previous_status: TrustStatus
    new_status: TrustStatus
    reason_code: str
    evidence_id: str = ""
    knowledge_revision: int = 0
    timestamp: int = 0


class SecurityFeedback(BaseModel):
    """Reviewable security feedback record (K09). Never directly mutates policy or trust."""

    model_config = ConfigDict(extra="forbid")

    feedback_id: str
    feedback_type: FeedbackType
    target_scope: str
    entity_id: str = ""
    reason: str
    submitted_by: str = "operator"
    state: FeedbackState = FeedbackState.SUBMITTED
    reviewer: Optional[str] = None
    review_reason: str = ""
    previous_state: Optional[str] = None
    new_state: Optional[str] = None
    knowledge_revision: int = 0
    created_at: int = 0
    updated_at: int = 0


# ---------------------------------------------------------------------------
# Phase 9: Enterprise Trust Intelligence Infrastructure Contracts (E02-E11)
# ---------------------------------------------------------------------------


class EnterpriseRole(str, Enum):
    """Role-based access control roles for enterprise governance (E03)."""

    ORG_ADMIN = "ORG_ADMIN"
    SECURITY_ADMIN = "SECURITY_ADMIN"
    SECURITY_REVIEWER = "SECURITY_REVIEWER"
    IT_HELPDESK = "IT_HELPDESK"
    DEPT_ADMIN = "DEPT_ADMIN"
    STANDARD_USER = "STANDARD_USER"
    AUDITOR = "AUDITOR"
    MANAGED_DEVICE = "MANAGED_DEVICE"
    MANAGED_AGENT = "MANAGED_AGENT"


class PolicyScopeLevel(str, Enum):
    """Hierarchical policy scope ordering (E04). Lower scopes cannot weaken higher floors."""

    GLOBAL_FLOOR = "GLOBAL_FLOOR"
    ORGANIZATION = "ORGANIZATION"
    DEPARTMENT = "DEPARTMENT"
    DEVICE = "DEVICE"
    USER = "USER"
    AGENT = "AGENT"
    TASK = "TASK"


class EnrollmentStatus(str, Enum):
    """Managed endpoint enrollment lifecycle state (E05)."""

    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    REVOKED = "REVOKED"


class ApprovalState(str, Enum):
    """Software governance approval workflow state (E07)."""

    REQUESTED = "REQUESTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


class OrganizationSpec(BaseModel):
    """Isolated enterprise organization and tenant boundary (E02)."""

    model_config = ConfigDict(extra="forbid")

    org_id: str
    tenant_id: str
    display_name: str
    created_at: int = 0
    status: Literal["ACTIVE", "SUSPENDED", "REVOKED"] = "ACTIVE"


class DepartmentSpec(BaseModel):
    """Enterprise department within an isolated organization/tenant (E02)."""

    model_config = ConfigDict(extra="forbid")

    dept_id: str
    org_id: str
    tenant_id: str
    name: str
    allowed_software: list[str] = Field(default_factory=list)


class ManagedEndpoint(BaseModel):
    """Enrolled enterprise endpoint metadata (E05). Never stores raw credentials."""

    model_config = ConfigDict(extra="forbid")

    device_id: str
    org_id: str
    tenant_id: str
    dept_id: str = "general"
    enrollment_status: EnrollmentStatus = EnrollmentStatus.PENDING
    credential_key_id: str = ""
    runtime_version: str = "0.1.0"
    deployment_profile: str = "personal_explicit"
    policy_version: str = "0.0.0"
    knowledge_revision: int = 0
    last_heartbeat_at: int = 0
    inspection_coverage: InspectionStatus = InspectionStatus.NOT_INSPECTED
    health_status: str = "unknown"


class HierarchicalPolicyRecord(BaseModel):
    """Versioned hierarchical policy record (E04)."""

    model_config = ConfigDict(extra="forbid")

    policy_id: str
    org_id: str
    tenant_id: str
    scope_level: PolicyScopeLevel
    scope_target: str = "*"
    version: int = 1
    denylisted_hosts: list[str] = Field(default_factory=list)
    allowlisted_hosts: list[str] = Field(default_factory=list)
    enforce_allowlist: bool = False
    blocked_software: list[str] = Field(default_factory=list)
    approved_software: list[str] = Field(default_factory=list)
    state: Literal["DRAFT", "REVIEWED", "ACTIVE", "REVOKED"] = "DRAFT"
    created_by: str = "system"
    approved_by: Optional[str] = None
    created_at: int = 0
    expires_at: Optional[int] = None


class SignedPolicyBundle(BaseModel):
    """Ed25519-signed policy bundle for endpoint distribution (E09)."""

    model_config = ConfigDict(extra="forbid")

    bundle_id: str
    org_id: str
    tenant_id: str
    issuer_id: str
    key_id: str
    policy_version: int
    scope_level: PolicyScopeLevel = PolicyScopeLevel.ORGANIZATION
    min_compat_version: str = "0.1.0"
    created_at: int
    expires_at: int
    content_digest_sha256: str
    policies: list[HierarchicalPolicyRecord] = Field(default_factory=list)
    signature_alg: str = "Ed25519"
    signature: str = ""
    revoked: bool = False


class SoftwareApprovalRequest(BaseModel):
    """Auditable software governance & approval record (E07). Qwen cannot approve."""

    model_config = ConfigDict(extra="forbid")

    approval_id: str
    org_id: str
    tenant_id: str
    dept_id: str
    target_os: str = "macos"
    software_id: str
    requested_version: str = "UNKNOWN"
    publisher: str = "UNKNOWN"
    official_source: bool = False
    artifact_integrity: str = "UNKNOWN"
    vulnerability_status: str = "UNKNOWN"
    ai_advisory_summary: str = ""
    state: ApprovalState = ApprovalState.REQUESTED
    approved_by: Optional[str] = None
    exception_expires_at: Optional[int] = None
    reason: str = ""
    created_at: int = 0
    updated_at: int = 0


class VerifiableSecurityReceipt(BaseModel):
    """Signed, hash-linked security receipt (E10). Never stores credentials or raw payloads."""

    model_config = ConfigDict(extra="forbid")

    receipt_id: str
    org_id: str
    tenant_id: str
    device_pseudonym: str
    agent_id: str = ""
    task_id: str = ""
    timestamp: int
    action_category: str
    destination_scope: str
    policy_version: str
    knowledge_revision: int = 0
    model_version: str = "none"
    prompt_version: str = "none"
    decision: Decision
    reason_codes: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    execution_outcome: ExecutionOutcome = ExecutionOutcome.ERROR_FAIL_CLOSED
    inspection_coverage: InspectionStatus = InspectionStatus.METADATA_ONLY
    prev_receipt_hash: str = ""
    receipt_hash: str = ""
    key_id: str = ""
    signature_alg: str = "Ed25519"
    signature: str = ""





