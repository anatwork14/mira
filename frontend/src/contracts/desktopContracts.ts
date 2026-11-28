export type ActionFamily =
  | "browser_navigation"
  | "network_request"
  | "software_download"
  | "artifact_inspection"
  | "mcp_tool_invocation"
  | "external_write"
  | "data_transfer"
  | "policy_simulation"
  | "security_assessment";

export type UnifiedDecisionOutcome = "ALLOW" | "HOLD" | "DENY";

export type EnforcementCapability =
  | "ADVISORY_ONLY"
  | "BROWSER_RULE_ENFORCEMENT"
  | "PRE_DISPATCH_MEDIATION"
  | "REQUEST_INSPECTION"
  | "RESPONSE_INSPECTION"
  | "UNSUPPORTED";

export type InspectionCoverage =
  | "FULLY_INSPECTED"
  | "METADATA_ONLY"
  | "PARTIALLY_INSPECTED"
  | "UNSUPPORTED"
  | "INSPECTION_FAILED";

export type DispatchStatus = "NOT_DISPATCHED" | "DISPATCHED" | "UNKNOWN";

export type EvidenceSufficiency = "SUFFICIENT" | "PARTIAL" | "INSUFFICIENT" | "NONE";

export type EnforcementExecutionOutcome =
  | "COMPLETED"
  | "BLOCKED_BEFORE_DISPATCH"
  | "RESULT_WITHHELD"
  | "FAILED"
  | "EXECUTION_OUTCOME_UNKNOWN";

export interface VerifiedRuntimeContext {
  authenticated_principal: string;
  task_identity: string | null;
  data_classification: string;
  resource_scope: string;
  inspection_coverage: string;
  enforcement_capability: string;
  policy_revision: number;
  knowledge_revision: number;
}

export interface SecurityActionEnvelope {
  schema_version: "1.0.0";
  event_id: string;
  correlation_id: string;
  adapter_identity: string;
  action_type: ActionFamily;
  operation: string;
  canonical_resource: string;
  destination: string;
  client_claimed_principal: string | null;
  client_claimed_task_id: string | null;
  client_claimed_data_class: string | null;
  verified: VerifiedRuntimeContext;
  timestamp: string;
}

export interface UnifiedDecision {
  schema_version: "1.0.0";
  decision_id: string;
  outcome: UnifiedDecisionOutcome;
  reason_codes: string[];
  risk_findings: string[];
  trust_breakdown: Record<string, unknown>;
  evidence_coverage: string;
  applicable_policy: string;
  required_approvals: string[];
  inspection_limitations: string[];
  model_invoked: boolean;
  model_version: string | null;
  knowledge_revision: number;
  policy_revision: number;
  expires_at: string | null;
  execution_eligible: boolean;
  authorization_granted: boolean;
  enforcement_applied: boolean;
}
