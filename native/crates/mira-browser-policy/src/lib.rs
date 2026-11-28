use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use thiserror::Error;

pub const DNR_SCHEMA_VERSION: &str = "1.0.0";
pub const MAX_DNR_RULES: usize = 5000;

#[derive(Debug, Error)]
pub enum CompilerError {
    #[error("unsupported policy semantics: {0}")]
    Unsupported(String),
    #[error("rule quota exceeded: {0} > {MAX_DNR_RULES}")]
    QuotaExceeded(usize),
    #[error("anti-rollback violation: candidate rev {candidate} < active rev {active}")]
    Rollback { active: u64, candidate: u64 },
    #[error("invalid ruleset hash or expired ruleset")]
    InvalidOrExpired,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CanonicalPolicyRule {
    pub host_pattern: String, // exact host or "*.suffix"
    pub match_mode: String,   // "exact" | "suffix"
    pub action: String,       // "block" | "allow" | "redirect"
    pub redirect_url: Option<String>,
    pub resource_types: Vec<String>,
    pub priority: u32,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DnrRule {
    pub id: u32,
    pub priority: u32,
    pub action: DnrAction,
    pub condition: DnrCondition,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DnrAction {
    #[serde(rename = "type")]
    pub kind: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub redirect: Option<DnrRedirect>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DnrRedirect {
    pub url: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DnrCondition {
    pub url_filter: String,
    pub resource_types: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DnrRulesetSnapshot {
    pub schema_version: String,
    pub policy_revision: u64,
    pub rule_ids: Vec<u32>,
    pub scope: String,
    pub priority_base: u32,
    pub content_hash: String,
    pub expires_at_epoch: u64,
    pub browser_compatibility: Vec<String>,
    pub issuing_authority: String,
    pub rules: Vec<DnrRule>,
}

fn sha256_hex(bytes: &[u8]) -> String {
    let mut h = Sha256::new();
    h.update(bytes);
    h.finalize().iter().map(|b| format!("{b:02x}")).collect()
}

pub fn compile_dnr_ruleset(
    policy_revision: u64,
    scope: &str,
    expires_at_epoch: u64,
    input: &[CanonicalPolicyRule],
) -> Result<DnrRulesetSnapshot, CompilerError> {
    if input.len() > MAX_DNR_RULES {
        return Err(CompilerError::QuotaExceeded(input.len()));
    }

    let mut rules = Vec::with_capacity(input.len());
    let mut rule_ids = Vec::with_capacity(input.len());

    for (idx, item) in input.iter().enumerate() {
        let host = item.host_pattern.trim().to_ascii_lowercase();
        if host.is_empty() || host == "*" || host == "*.*" {
            return Err(CompilerError::Unsupported("wildcard-all host prohibited".into()));
        }
        if !host.is_ascii() {
            return Err(CompilerError::Unsupported("non-ASCII host must be punycode-normalized first".into()));
        }
        let url_filter = match item.match_mode.as_str() {
            "exact" => format!("||{host}^"),
            "suffix" => {
                let clean = host.trim_start_matches("*.");
                if clean.is_empty() || !clean.contains('.') {
                    return Err(CompilerError::Unsupported("suffix must include at least one dot".into()));
                }
                format!("||{clean}^")
            }
            other => return Err(CompilerError::Unsupported(format!("match_mode {other}"))),
        };

        let action = match item.action.as_str() {
            "block" => DnrAction { kind: "block".into(), redirect: None },
            "allow" => DnrAction { kind: "allow".into(), redirect: None },
            "redirect" => {
                let url = item.redirect_url.clone().ok_or_else(|| CompilerError::Unsupported("redirect missing url".into()))?;
                DnrAction { kind: "redirect".into(), redirect: Some(DnrRedirect { url }) }
            }
            other => return Err(CompilerError::Unsupported(format!("action {other}"))),
        };

        let rtypes = if item.resource_types.is_empty() {
            vec!["main_frame".into(), "sub_frame".into(), "xmlhttprequest".into()]
        } else {
            item.resource_types.clone()
        };

        let id = (idx + 1) as u32;
        rule_ids.push(id);
        rules.push(DnrRule {
            id,
            priority: item.priority.max(1),
            action,
            condition: DnrCondition {
                url_filter,
                resource_types: rtypes,
            },
        });
    }

    let canonical_rules = serde_json::to_vec(&rules).unwrap_or_default();
    let content_hash = sha256_hex(&canonical_rules);

    Ok(DnrRulesetSnapshot {
        schema_version: DNR_SCHEMA_VERSION.into(),
        policy_revision,
        rule_ids,
        scope: scope.into(),
        priority_base: 1,
        content_hash,
        expires_at_epoch,
        browser_compatibility: vec!["chrome".into(), "edge".into()],
        issuing_authority: "mira-daemon".into(),
        rules,
    })
}

pub fn validate_ruleset_update(
    active_revision: u64,
    now_epoch: u64,
    snapshot: &DnrRulesetSnapshot,
) -> Result<(), CompilerError> {
    if snapshot.policy_revision < active_revision {
        return Err(CompilerError::Rollback {
            active: active_revision,
            candidate: snapshot.policy_revision,
        });
    }
    if snapshot.expires_at_epoch <= now_epoch {
        return Err(CompilerError::InvalidOrExpired);
    }
    let expected_hash = sha256_hex(&serde_json::to_vec(&snapshot.rules).unwrap_or_default());
    if expected_hash != snapshot.content_hash {
        return Err(CompilerError::InvalidOrExpired);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn compiles_deterministic_dnr_and_enforces_anti_rollback() {
        let rules = vec![CanonicalPolicyRule {
            host_pattern: "blocked.target.local".into(),
            match_mode: "exact".into(),
            action: "block".into(),
            redirect_url: None,
            resource_types: vec!["main_frame".into(), "xmlhttprequest".into()],
            priority: 10,
        }];
        let s1 = compile_dnr_ruleset(5, "browser-guard", 9_999_999_999, &rules).unwrap();
        let s2 = compile_dnr_ruleset(5, "browser-guard", 9_999_999_999, &rules).unwrap();
        assert_eq!(s1.content_hash, s2.content_hash);
        assert_eq!(s1.rules[0].condition.url_filter, "||blocked.target.local^");
        assert!(validate_ruleset_update(4, 1000, &s1).is_ok());

        let old = compile_dnr_ruleset(3, "browser-guard", 9_999_999_999, &rules).unwrap();
        assert!(matches!(validate_ruleset_update(5, 1000, &old), Err(CompilerError::Rollback { .. })));
    }

    #[test]
    fn rejects_unsupported_wildcard_and_non_ascii() {
        let bad = vec![CanonicalPolicyRule {
            host_pattern: "*".into(),
            match_mode: "exact".into(),
            action: "block".into(),
            redirect_url: None,
            resource_types: vec![],
            priority: 1,
        }];
        assert!(matches!(compile_dnr_ruleset(1, "s", 9999, &bad), Err(CompilerError::Unsupported(_))));

        let non_ascii = vec![CanonicalPolicyRule {
            host_pattern: "tệp.local".into(),
            match_mode: "exact".into(),
            action: "block".into(),
            redirect_url: None,
            resource_types: vec![],
            priority: 1,
        }];
        assert!(matches!(compile_dnr_ruleset(1, "s", 9999, &non_ascii), Err(CompilerError::Unsupported(_))));
    }
}
