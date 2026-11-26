"""Public, uncalibrated heuristic; score is never a safety probability or permission."""
import time
from types import MappingProxyType
from mira.contracts import SecurityEvidence, TrustProfile, TrustStatus

WEIGHTS = MappingProxyType({"minimum_coverage": .5, "minimum_sources": 2, "review_threshold": 70, "concern_threshold": 40, "malicious_threshold": -.8})


def compute_trust(scope, evidence, *, now=None, knowledge_version=0):
    now = int(time.time()) if now is None else now
    records = [SecurityEvidence.model_validate(e) for e in evidence]
    # Duplicate IDs cannot inflate coverage; latest version wins.
    records = list({e.evidence_id: e for e in sorted(records, key=lambda e: e.knowledge_version)}.values())
    scoped = [e for e in records if e.scope in {scope, "*"} and e.verification_state == "verified" and e.observed_at <= now]
    active = [e for e in scoped if e.expires_at > now]
    profile = TrustProfile(scope=scope, knowledge_version=knowledge_version)
    if not active:
        if scoped:
            profile.status, profile.change_reason = TrustStatus.STALE, "expired_evidence"
        return profile
    profile.evidence_ids = sorted(e.evidence_id for e in active)
    profile.last_verified = max(e.observed_at for e in active)
    profile.expires_at = min(e.expires_at for e in active)
    profile.evidence_coverage = min(1., sum(max(e.reliability for e in active if e.source == s) for s in {e.source for e in active}) / WEIGHTS["minimum_sources"])
    if any(e.signed_value <= WEIGHTS["malicious_threshold"] and e.reliability >= .8 for e in active):
        profile.trust_score, profile.status, profile.override_active, profile.change_reason = 0., TrustStatus.OVERRIDDEN_MALICIOUS, True, "verified_malicious_evidence"
        return profile
    if len({e.source for e in active}) < WEIGHTS["minimum_sources"] or profile.evidence_coverage < WEIGHTS["minimum_coverage"]:
        return profile
    weights = [e.reliability * e.severity_weight for e in active]
    if not sum(weights):
        return profile
    profile.trust_score = 50 * (1 + sum(e.signed_value*w for e,w in zip(active,weights))/sum(weights))
    profile.status = TrustStatus.HIGH_CONCERN if profile.trust_score < 40 else TrustStatus.REVIEW if profile.trust_score < 70 else TrustStatus.HIGHER_OBSERVED_TRUST
    profile.change_reason = "weighted_observed_evidence"
    return profile
