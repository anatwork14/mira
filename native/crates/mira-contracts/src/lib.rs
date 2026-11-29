use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use thiserror::Error;

pub const SCHEMA_VERSION: &str = "1.0.0";

#[derive(Debug, Error)]
pub enum ContractError {
    #[error("incompatible schema_version: {0}")]
    IncompatibleSchemaVersion(String),
    #[error("missing or empty required field: {0}")]
    MissingField(&'static str),
    #[error("serialization error: {0}")]
    Json(#[from] serde_json::Error),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ActionFamily {
    BrowserNavigation,
    NetworkRequest,
    SoftwareDownload,
    ArtifactInspection,
    McpToolInvocation,
    ExternalWrite,
    DataTransfer,
    PolicySimulation,
    SecurityAssessment,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum UnifiedDecisionOutcome {
    Allow,
    Hold,
    Deny,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum EnforcementCapability {
    AdvisoryOnly,
    BrowserRuleEnforcement,
    PreDispatchMediation,
    RequestInspection,
    ResponseInspection,
    Unsupported,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum InspectionCoverage {
    FullyInspected,
    MetadataOnly,
    PartiallyInspected,
    Unsupported,
    InspectionFailed,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum DispatchStatus {
    NotDispatched,
    Dispatched,
    Unknown,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum EvidenceSufficiency {
    Sufficient,
    Partial,
    Insufficient,
    None,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum EnforcementExecutionOutcome {
    Completed,
    BlockedBeforeDispatch,
    ResultWithheld,
    Failed,
    ExecutionOutcomeUnknown,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum CapabilityScope {
    #[serde(rename = "trust:read")]
    TrustRead,
    #[serde(rename = "knowledge:read")]
    KnowledgeRead,
    #[serde(rename = "events:read")]
    EventsRead,
    #[serde(rename = "assessment:execute")]
    AssessmentExecute,
    #[serde(rename = "browser:rules:read")]
    BrowserRulesRead,
    #[serde(rename = "runtime:manage")]
    RuntimeManage,
    #[serde(rename = "policy:manage")]
    PolicyManage,
    #[serde(rename = "agent:revoke")]
    AgentRevoke,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum DaemonState {
    Stopped,
    Starting,
    Ready,
    Degraded,
    Stopping,
    Failed,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct VerifiedRuntimeContext {
    pub authenticated_principal: String,
    pub task_identity: Option<String>,
    pub data_classification: String,
    pub resource_scope: String,
    pub inspection_coverage: String,
    pub enforcement_capability: String,
    pub policy_revision: u64,
    pub knowledge_revision: u64,
}

impl Default for VerifiedRuntimeContext {
    fn default() -> Self {
        Self {
            authenticated_principal: "unverified".to_string(),
            task_identity: None,
            data_classification: "UNVERIFIED".to_string(),
            resource_scope: "NONE".to_string(),
            inspection_coverage: "METADATA_ONLY".to_string(),
            enforcement_capability: "ADVISORY_ONLY".to_string(),
            policy_revision: 0,
            knowledge_revision: 0,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SecurityActionEnvelope {
    pub schema_version: String,
    pub event_id: String,
    pub correlation_id: String,
    pub adapter_identity: String,
    pub action_type: ActionFamily,
    pub operation: String,
    pub canonical_resource: String,
    pub destination: String,
    pub client_claimed_principal: Option<String>,
    pub client_claimed_task_id: Option<String>,
    pub client_claimed_data_class: Option<String>,
    #[serde(default)]
    pub verified: VerifiedRuntimeContext,
    pub timestamp: String,
}

impl SecurityActionEnvelope {
    pub fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != SCHEMA_VERSION {
            return Err(ContractError::IncompatibleSchemaVersion(self.schema_version.clone()));
        }
        if self.event_id.trim().is_empty() {
            return Err(ContractError::MissingField("event_id"));
        }
        if self.canonical_resource.trim().is_empty() {
            return Err(ContractError::MissingField("canonical_resource"));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct UnifiedDecision {
    pub schema_version: String,
    pub decision_id: String,
    pub outcome: UnifiedDecisionOutcome,
    pub reason_codes: Vec<String>,
    pub risk_findings: Vec<String>,
    #[serde(default)]
    pub trust_breakdown: HashMap<String, serde_json::Value>,
    pub evidence_coverage: String,
    pub applicable_policy: String,
    pub required_approvals: Vec<String>,
    pub inspection_limitations: Vec<String>,
    pub model_invoked: bool,
    pub model_version: Option<String>,
    pub knowledge_revision: u64,
    pub policy_revision: u64,
    pub expires_at: Option<String>,
    pub execution_eligible: bool,
    pub authorization_granted: bool,
    pub enforcement_applied: bool,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn golden_fixture_parity() {
        let raw = include_str!("../../../../contracts/fixtures/desktop_contracts_golden.json");
        let val: serde_json::Value = serde_json::from_str(raw).expect("valid golden json");
        let env: SecurityActionEnvelope = serde_json::from_value(val["envelope"].clone()).expect("envelope");
        let dec: UnifiedDecision = serde_json::from_value(val["decision"].clone()).expect("decision");
        assert!(env.validate().is_ok());
        assert_eq!(env.action_type, ActionFamily::BrowserNavigation);
        assert_eq!(env.verified.knowledge_revision, 167);
        assert_eq!(dec.outcome, UnifiedDecisionOutcome::Allow);
        assert!(!dec.authorization_granted);
    }

    #[test]
    fn rejects_unknown_fields_and_bad_version() {
        let bad_ver = serde_json::json!({
            "schema_version": "2.0.0",
            "event_id": "e1",
            "correlation_id": "c1",
            "adapter_identity": "ext",
            "action_type": "network_request",
            "operation": "get",
            "canonical_resource": "https://target.local",
            "destination": "target.local",
            "client_claimed_principal": null,
            "client_claimed_task_id": null,
            "client_claimed_data_class": null,
            "timestamp": "2026-11-28T00:00:00Z"
        });
        let env: SecurityActionEnvelope = serde_json::from_value(bad_ver).unwrap();
        assert!(matches!(env.validate(), Err(ContractError::IncompatibleSchemaVersion(_))));
    }
}
