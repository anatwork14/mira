"""Unified Security Action Envelope & Decision Contract (Phase D1).

Rules:
- Externally supplied client claims are quarantined from runtime-verified fields.
- An untrusted client can never assert verified identity, admin privileges,
  trusted data classification, full inspection coverage, or valid authorization.
- Assessment (ALLOW/HOLD/DENY), Authorization, Enforcement, and Execution
  Outcome remain strictly separated.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


SCHEMA_VERSION = "1.0.0"


class ActionFamily(str, Enum):
    BROWSER_NAVIGATION = "browser_navigation"
    NETWORK_REQUEST = "network_request"
    SOFTWARE_DOWNLOAD = "software_download"
    ARTIFACT_INSPECTION = "artifact_inspection"
    MCP_TOOL_INVOCATION = "mcp_tool_invocation"
    EXTERNAL_WRITE = "external_write"
    DATA_TRANSFER = "data_transfer"
    POLICY_SIMULATION = "policy_simulation"
    SECURITY_ASSESSMENT = "security_assessment"


class UnifiedDecisionOutcome(str, Enum):
    ALLOW = "ALLOW"
    HOLD = "HOLD"
    DENY = "DENY"


class EnforcementCapability(str, Enum):
    ADVISORY_ONLY = "ADVISORY_ONLY"
    BROWSER_RULE_ENFORCEMENT = "BROWSER_RULE_ENFORCEMENT"
    PRE_DISPATCH_MEDIATION = "PRE_DISPATCH_MEDIATION"
    REQUEST_INSPECTION = "REQUEST_INSPECTION"
    RESPONSE_INSPECTION = "RESPONSE_INSPECTION"
    UNSUPPORTED = "UNSUPPORTED"


class InspectionCoverage(str, Enum):
    FULLY_INSPECTED = "FULLY_INSPECTED"
    METADATA_ONLY = "METADATA_ONLY"
    PARTIALLY_INSPECTED = "PARTIALLY_INSPECTED"
    UNSUPPORTED = "UNSUPPORTED"
    INSPECTION_FAILED = "INSPECTION_FAILED"


class DispatchStatus(str, Enum):
    NOT_DISPATCHED = "NOT_DISPATCHED"
    DISPATCHED = "DISPATCHED"
    UNKNOWN = "UNKNOWN"


class EvidenceSufficiency(str, Enum):
    SUFFICIENT = "SUFFICIENT"
    PARTIAL = "PARTIAL"
    INSUFFICIENT = "INSUFFICIENT"
    NONE = "NONE"


class EnforcementExecutionOutcome(str, Enum):
    COMPLETED = "COMPLETED"
    BLOCKED_BEFORE_DISPATCH = "BLOCKED_BEFORE_DISPATCH"
    RESULT_WITHHELD = "RESULT_WITHHELD"
    FAILED = "FAILED"
    EXECUTION_OUTCOME_UNKNOWN = "EXECUTION_OUTCOME_UNKNOWN"


class VerifiedRuntimeContext(BaseModel):
    """Fields populated exclusively by trusted MIRA Core / Daemon runtime state."""

    model_config = ConfigDict(extra="forbid")

    authenticated_principal: str = "unverified"
    task_identity: Optional[str] = None
    data_classification: str = "UNVERIFIED"
    resource_scope: str = "NONE"
    inspection_coverage: str = "METADATA_ONLY"
    enforcement_capability: str = "ADVISORY_ONLY"
    policy_revision: int = Field(default=0, ge=0)
    knowledge_revision: int = Field(default=0, ge=0)


class SecurityActionEnvelope(BaseModel):
    """Canonical versioned action envelope shared across Desktop, Browser, Proxy, and MCP."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default=SCHEMA_VERSION, pattern=r"^1\.0\.0$")
    event_id: str = Field(min_length=1)
    correlation_id: str = Field(min_length=1)
    adapter_identity: str = Field(min_length=1)
    action_type: ActionFamily
    operation: str = Field(min_length=1)
    canonical_resource: str = Field(min_length=1)
    destination: str = ""
    client_claimed_principal: Optional[str] = None
    client_claimed_task_id: Optional[str] = None
    client_claimed_data_class: Optional[str] = None
    verified: VerifiedRuntimeContext = Field(default_factory=VerifiedRuntimeContext)
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @classmethod
    def from_untrusted_client(
        cls,
        *,
        event_id: str,
        correlation_id: str,
        adapter_identity: str,
        action_type: ActionFamily,
        operation: str,
        canonical_resource: str,
        destination: str = "",
        claimed_principal: Optional[str] = None,
        claimed_task_id: Optional[str] = None,
        claimed_data_class: Optional[str] = None,
        verified: Optional[VerifiedRuntimeContext] = None,
    ) -> "SecurityActionEnvelope":
        """Construct an envelope ensuring untrusted claims never populate verified fields."""
        return cls(
            event_id=event_id,
            correlation_id=correlation_id,
            adapter_identity=adapter_identity,
            action_type=action_type,
            operation=operation,
            canonical_resource=canonical_resource,
            destination=destination,
            client_claimed_principal=claimed_principal,
            client_claimed_task_id=claimed_task_id,
            client_claimed_data_class=claimed_data_class,
            verified=verified or VerifiedRuntimeContext(),
        )


class UnifiedDecision(BaseModel):
    """Canonical security assessment/decision separating assessment from authorization & enforcement."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default=SCHEMA_VERSION, pattern=r"^1\.0\.0$")
    decision_id: str = Field(min_length=1)
    outcome: UnifiedDecisionOutcome
    reason_codes: list[str] = Field(default_factory=list)
    risk_findings: list[str] = Field(default_factory=list)
    trust_breakdown: dict[str, Any] = Field(default_factory=dict)
    evidence_coverage: str = "NONE"
    applicable_policy: str = "default"
    required_approvals: list[str] = Field(default_factory=list)
    inspection_limitations: list[str] = Field(default_factory=list)
    model_invoked: bool = False
    model_version: Optional[str] = None
    knowledge_revision: int = Field(default=0, ge=0)
    policy_revision: int = Field(default=0, ge=0)
    expires_at: Optional[str] = None
    execution_eligible: bool = False
    authorization_granted: bool = False
    enforcement_applied: bool = False
