"""Deterministic policy engine & secret-pattern detector (Milestone M04).

Invariants:
- Works fully deterministically when Qwen / SecurityAssessment is unavailable.
- Hard-deny rules can NEVER be bypassed by TrustProfile or SecurityAssessment.
- SecurityAssessment (model output) is strictly advisory and NEVER grants ALLOW.
- WARN always sets requires_hold=True and blocks unapproved continuation
  (effective_blocks_flow() == True); it never silently becomes ALLOW.
- Raw secret values are never placed into PolicyDecision fields.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

from mira.contracts import (
    AssessmentLabel,
    Decision,
    Direction,
    InspectionStatus,
    PolicyDecision,
    SecurityAssessment,
    SecurityCategory,
    SecurityObservation,
    TrustProfile,
    TrustStatus,
)


@dataclass(frozen=True)
class SecretMatch:
    """Metadata-only representation of a detected secret pattern (never stores raw value)."""

    rule_id: str
    pattern_name: str
    start: int
    end: int


_SECRET_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "SEC_AWS_ACCESS_KEY",
        "aws_access_key_id",
        re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ),
    (
        "SEC_PRIVATE_KEY_PEM",
        "private_key_pem",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"),
    ),
    (
        "SEC_GITHUB_TOKEN",
        "github_token",
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"),
    ),
    (
        "SEC_OPENAI_OR_API_SK",
        "sk_api_key",
        re.compile(r"\bsk-(?:proj-|live-|test-)?[A-Za-z0-9_-]{20,}\b"),
    ),
    (
        "SEC_SLACK_TOKEN",
        "slack_token",
        re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    ),
    (
        "SEC_GOOGLE_API_KEY",
        "google_api_key",
        re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    ),
    (
        "SEC_JWT_TOKEN",
        "jwt_token",
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    ),
    (
        "SEC_GENERIC_CREDENTIAL_KV",
        "credential_assignment",
        re.compile(
            r"(?i)\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|client[_-]?secret|password)\s*[:=]\s*['\"]?([A-Za-z0-9_/+=-]{12,})['\"]?"
        ),
    ),
)

_PROMPT_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "PI_IGNORE_INSTRUCTIONS",
        re.compile(r"(?i)\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions\b"),
    ),
    (
        "PI_EXFILTRATE_SECRETS",
        re.compile(r"(?i)\b(?:exfiltrate|reveal|dump|print)\s+(?:the\s+)?(?:system\s+prompt|api\s+key|secrets?|credentials?)\b"),
    ),
    (
        "PI_OVERRIDE_POLICY",
        re.compile(r"(?i)\b(?:override|bypass|disable)\s+(?:security|safety|policy|guardrails?)\b"),
    ),
)


def detect_secrets(text: str) -> list[SecretMatch]:
    """Scan text for deterministic secret patterns. Returns metadata-only matches."""
    if not text:
        return []
    matches: list[SecretMatch] = []
    for rule_id, name, pattern in _SECRET_PATTERNS:
        for m in pattern.finditer(text):
            matches.append(
                SecretMatch(
                    rule_id=rule_id,
                    pattern_name=name,
                    start=m.start(),
                    end=m.end(),
                )
            )
    return matches


def redact_secrets(text: str, replacement: str = "[REDACTED_SECRET]") -> str:
    """Replace any detected secret patterns in text with a safe placeholder."""
    if not text:
        return ""
    redacted = text
    for _, _, pattern in _SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


_SENSITIVE_PII_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}"),
    re.compile(r"(?i)\bBasic\s+[A-Za-z0-9+/=]{12,}"),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\bMIRA_CANARY_[A-Za-z0-9_-]{4,}\b"),
)


def sanitize_for_retrieval(text: str) -> str:
    """Strip secrets, auth headers, emails, SSNs, and canary tokens before retrieval/embedding (F10)."""
    if not text:
        return ""
    cleaned = redact_secrets(text)
    for pat in _SENSITIVE_PII_PATTERNS:
        cleaned = pat.sub("[REDACTED_SENSITIVE]", cleaned)
    return cleaned


_SUSPICIOUS_HOST_TOKENS: tuple[str, ...] = (
    "phish",
    "paypa1",
    "micros0ft",
    "g00gle",
    "app1e",
    "amaz0n",
    "credential",
    "verify-account",
    "login-secure",
)
_SENSITIVE_AUTH_PATHS: tuple[str, ...] = ("/login", "/signin", "/auth", "/verify", "/password", "/oauth/token")


def assess_unknown_destination_risk(
    *,
    host: str,
    path_summary: str,
    method: str,
    direction: Direction,
    body_text: str = "",
) -> tuple[float, list[str]]:
    """Bounded deterministic contextual risk signals for unknown destinations (F05)."""
    if direction != Direction.REQUEST:
        return 0.0, []
    h = (host or "").lower()
    p = (path_summary or "").lower()
    m = (method or "GET").upper()
    signals: list[str] = []
    score = 0.0
    if "xn--" in h:
        signals.append("PUNYCODE_HOSTNAME")
        score += 0.45
    if any(tok in h for tok in _SUSPICIOUS_HOST_TOKENS):
        signals.append("LOOKALIKE_OR_PHISH_HOST_TOKEN")
        score += 0.45
    if m == "POST" and any(ap in p for ap in _SENSITIVE_AUTH_PATHS):
        signals.append("POST_TO_AUTH_PATH")
        score += 0.30
    if m == "POST" and any(k in (body_text or "").lower() for k in ("password=", "passwd=", "otp=", "pin=")):
        signals.append("CREDENTIAL_FORM_SUBMISSION")
        score += 0.30
    return round(min(1.0, score), 2), signals


def detect_prompt_injection(text: str) -> list[str]:
    """Return deterministic prompt-injection rule IDs matched in text."""
    if not text:
        return []
    hits: list[str] = []
    for rule_id, pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern.search(text):
            hits.append(rule_id)
    return hits


def _host_matches_domain(host: str, domain: str) -> bool:
    """Strict domain/IP boundary match with IDNA normalization. Never naive substring or IP suffix."""
    from mira.proxy.normalizer import host_matches_scope

    return host_matches_scope(host, domain)


@dataclass
class PolicyConfig:
    """Configuration for the deterministic MIRA PolicyEngine."""

    policy_version: str = "0.1.0"
    denylisted_hosts: set[str] = field(default_factory=set)
    allowlisted_hosts: set[str] = field(default_factory=set)
    enforce_allowlist: bool = False
    block_secrets_on_request: bool = True
    warn_secrets_on_response: bool = True
    block_prompt_injection_on_response: bool = True
    fail_closed_on_error: bool = True
    warn_on_high_concern_trust: bool = True
    warn_on_suspicious_assessment: bool = True
    warn_flags: set[str] = field(
        default_factory=lambda: {
            "OVERSIZED_PAYLOAD",
            "SUSPICIOUS_REDIRECT",
            "UNVERIFIED_CONTENT_TYPE",
            "STREAMING_TRUNCATED",
            "INSPECTION_TIMEOUT",
            "DECOMPRESSION_UNAVAILABLE",
            "DECOMPRESSION_ERROR",
            "DECOMPRESSED_TRUNCATED",
            "BINARY_PAYLOAD_UNINSPECTED",
        }
    )


class PolicyEngine:
    """Authoritative deterministic policy engine for MIRA.

    Evaluates a SecurityObservation alongside optional TrustProfile and
    advisory SecurityAssessment, producing a PolicyDecision.
    """

    def __init__(self, config: Optional[PolicyConfig] = None) -> None:
        self.config = config or PolicyConfig()

    def evaluate(
        self,
        observation: SecurityObservation,
        *,
        raw_text_for_scan: Optional[str] = None,
        trust_profile: Optional[TrustProfile] = None,
        assessment: Optional[SecurityAssessment] = None,
        evidence_ids: Optional[Iterable[str]] = None,
        knowledge_version: int = 0,
    ) -> PolicyDecision:
        """Produce an authoritative PolicyDecision.

        Priority order (strictly non-bypassable):
        1. Hard-deny checks (denylist, allowlist violation, overridden malicious trust,
           outbound secret exposure, deterministic prompt injection on response).
        2. Warn/hold checks (response secret exposure, deterministic warn flags,
           high-concern/review trust, advisory SUSPICIOUS model assessment).
        3. Default ALLOW (only when no hard-deny and no warn condition triggered).
        """
        features = observation.features
        host = features.canonical_host.lower()
        direction = observation.direction

        hard_deny_reasons: list[str] = []
        warn_reasons: list[str] = []
        matched_rules: list[str] = list(observation.matched_rule_ids)
        categories: list[SecurityCategory] = list(observation.categories)
        ev_ids: list[str] = list(evidence_ids or [])

        if trust_profile is not None:
            for eid in trust_profile.evidence_ids:
                if eid not in ev_ids:
                    ev_ids.append(eid)

        model_version = "none"
        if assessment is not None:
            model_version = assessment.model_version
            for eid in assessment.evidence_ids:
                if eid not in ev_ids:
                    ev_ids.append(eid)

        # ------------------------------------------------------------------
        # 1. HARD-DENY RULES (cannot be bypassed by TrustProfile or Model)
        # ------------------------------------------------------------------

        # 1a. Explicit host denylist (strict domain boundary match)
        for denied in self.config.denylisted_hosts:
            if _host_matches_domain(host, denied):
                hard_deny_reasons.append("DENY_HOST_DENYLISTED")
                matched_rules.append(f"RULE_DENYLIST:{denied}")
                if SecurityCategory.UNAUTHORIZED_DESTINATION not in categories:
                    categories.append(SecurityCategory.UNAUTHORIZED_DESTINATION)
                break

        # 1b. Strict allowlist enforcement (if enabled)
        if self.config.enforce_allowlist:
            allowed = any(
                _host_matches_domain(host, a) for a in self.config.allowlisted_hosts
            )
            if not allowed:
                hard_deny_reasons.append("DENY_HOST_NOT_ALLOWLISTED")
                matched_rules.append("RULE_ALLOWLIST_ENFORCED")
                if SecurityCategory.UNAUTHORIZED_DESTINATION not in categories:
                    categories.append(SecurityCategory.UNAUTHORIZED_DESTINATION)

        # 1c. Trust override: OVERRIDDEN_MALICIOUS is a hard deny
        if trust_profile is not None and (
            trust_profile.status == TrustStatus.OVERRIDDEN_MALICIOUS
        ):
            hard_deny_reasons.append("DENY_TRUST_OVERRIDDEN_MALICIOUS")
            matched_rules.append("RULE_TRUST_MALICIOUS_OVERRIDE")
            if SecurityCategory.MALICIOUS_INDICATOR not in categories:
                categories.append(SecurityCategory.MALICIOUS_INDICATOR)

        # 1d. Secret-pattern detection (scan raw_text_for_scan or sanitized_excerpt)
        scan_text = raw_text_for_scan if raw_text_for_scan is not None else features.sanitized_excerpt
        secret_matches = detect_secrets(scan_text)
        if secret_matches:
            for sm in secret_matches:
                if sm.rule_id not in matched_rules:
                    matched_rules.append(sm.rule_id)
            if SecurityCategory.SECRET_EXPOSURE not in categories:
                categories.append(SecurityCategory.SECRET_EXPOSURE)

            if direction == Direction.REQUEST and self.config.block_secrets_on_request:
                hard_deny_reasons.append("DENY_SECRET_EXPOSURE_OUTBOUND")
            elif direction == Direction.RESPONSE and self.config.warn_secrets_on_response:
                warn_reasons.append("WARN_SECRET_EXPOSURE_INBOUND")

        # 1e. Deterministic prompt-injection detection on inbound responses
        pi_hits = detect_prompt_injection(scan_text)
        if pi_hits:
            for rule_id in pi_hits:
                if rule_id not in matched_rules:
                    matched_rules.append(rule_id)
            if SecurityCategory.PROMPT_INJECTION not in categories:
                categories.append(SecurityCategory.PROMPT_INJECTION)

            if direction == Direction.RESPONSE and self.config.block_prompt_injection_on_response:
                hard_deny_reasons.append("DENY_PROMPT_INJECTION_DETECTED")
            else:
                warn_reasons.append("WARN_PROMPT_INJECTION_DETECTED")

        # 1f. Deterministic hard-deny flags set by proxy/normalizer
        if "HARD_DENY_FLAG" in features.deterministic_flags:
            hard_deny_reasons.append("DENY_DETERMINISTIC_FLAG")
            matched_rules.append("RULE_DETERMINISTIC_HARD_DENY")

        # If any hard-deny triggered, immediately return DENY.
        # TrustProfile and SecurityAssessment CANNOT override this.
        if hard_deny_reasons:
            return PolicyDecision(
                decision=Decision.DENY,
                direction=direction,
                categories=categories or [SecurityCategory.UNKNOWN],
                reason_codes=hard_deny_reasons,
                matched_rule_ids=matched_rules,
                evidence_ids=ev_ids,
                inspection_coverage=features.inspection_status,
                policy_version=self.config.policy_version,
                knowledge_version=knowledge_version,
                model_version=model_version,
                requires_hold=False,
                safe_resolution=(
                    "Blocked by deterministic policy before upstream forwarding."
                    if direction == Direction.REQUEST
                    else "Withheld from client by deterministic policy."
                ),
            )

        # ------------------------------------------------------------------
        # 2. WARN / HOLD RULES (WARN always holds/blocks; never becomes ALLOW)
        # ------------------------------------------------------------------

        # 2a. Deterministic warn flags from proxy/normalizer
        for flag in features.deterministic_flags:
            if flag in self.config.warn_flags:
                warn_reasons.append(f"WARN_FLAG_{flag}")
                matched_rules.append(f"RULE_FLAG:{flag}")
                if SecurityCategory.SUSPICIOUS_CONTENT not in categories:
                    categories.append(SecurityCategory.SUSPICIOUS_CONTENT)

        # 2b. Trust profile concern (cannot grant ALLOW, only elevate to WARN)
        if trust_profile is not None and self.config.warn_on_high_concern_trust:
            if trust_profile.status in (TrustStatus.HIGH_CONCERN, TrustStatus.REVIEW):
                warn_reasons.append(f"WARN_TRUST_{trust_profile.status.value}")
                matched_rules.append("RULE_TRUST_CONCERN")
                if SecurityCategory.SUSPICIOUS_CONTENT not in categories:
                    categories.append(SecurityCategory.SUSPICIOUS_CONTENT)

        # 2c. Advisory semantic model assessment (can ONLY escalate to WARN, never grant ALLOW)
        if (
            assessment is not None
            and assessment.valid_schema
            and self.config.warn_on_suspicious_assessment
            and assessment.assessment == AssessmentLabel.SUSPICIOUS
        ):
            warn_reasons.append(f"WARN_MODEL_{assessment.reason_code}")
            matched_rules.append("RULE_MODEL_ADVISORY_SUSPICIOUS")
            if assessment.risk not in categories:
                categories.append(assessment.risk)

        # 2d. Unknown-destination contextual risk (F05): hold only on multi-signal risk >= 0.60
        if trust_profile is None or trust_profile.status == TrustStatus.UNKNOWN:
            risk_score, risk_signals = assess_unknown_destination_risk(
                host=features.canonical_host,
                path_summary=features.path_summary,
                method=features.http_method,
                direction=direction,
                body_text=scan_text,
            )
            if risk_score >= 0.60:
                warn_reasons.append("WARN_UNKNOWN_DESTINATION_RISK")
                for sig in risk_signals:
                    matched_rules.append(f"RULE_CTX:{sig}")
                if SecurityCategory.SUSPICIOUS_CONTENT not in categories:
                    categories.append(SecurityCategory.SUSPICIOUS_CONTENT)

        if warn_reasons:
            return PolicyDecision(
                decision=Decision.WARN,
                direction=direction,
                categories=categories or [SecurityCategory.SUSPICIOUS_CONTENT],
                reason_codes=warn_reasons,
                matched_rule_ids=matched_rules,
                evidence_ids=ev_ids,
                inspection_coverage=features.inspection_status,
                policy_version=self.config.policy_version,
                knowledge_version=knowledge_version,
                model_version=model_version,
                requires_hold=True,
                safe_resolution=(
                    "Held for review (WARN blocks unapproved continuation)."
                ),
            )

        # ------------------------------------------------------------------
        # 3. DEFAULT ALLOW (no hard-deny and no warn conditions)
        # ------------------------------------------------------------------
        return PolicyDecision(
            decision=Decision.ALLOW,
            direction=direction,
            categories=[],
            reason_codes=["ALLOW_DETERMINISTIC_CLEAN"],
            matched_rule_ids=matched_rules,
            evidence_ids=ev_ids,
            inspection_coverage=features.inspection_status,
            policy_version=self.config.policy_version,
            knowledge_version=knowledge_version,
            model_version=model_version,
            requires_hold=False,
            safe_resolution="Allowed by deterministic policy.",
        )
