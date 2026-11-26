"""Independent trust dimensions; only an explicit deterministic policy authorizes."""
from mira.contracts import (ContextualTrustProfile, TrustProfile, TrustStatus, AssessmentLabel,
                            TemporalSignal, PolicyDecision, Decision, SessionContext)


def build_contextual_trust(scope,*,now,destination_trust=None,software_version_trust=None,
                           artifact_integrity='UNKNOWN',session=None,evidence_coverage=0.0,
                           current_action_risk=AssessmentLabel.UNKNOWN,temporal_signals=(),
                           policy_decision=None,signal_ttl=120):
    if not scope or scope=='*' or not 1<=signal_ttl<=300:
        raise ValueError('concrete scope and bounded signal TTL required')
    reasons=[]
    def fresh(profile,expected_scope=None):
        if profile is None: return None
        profile=TrustProfile.model_validate(profile).model_copy(deep=True)
        if expected_scope and profile.scope!=expected_scope:
            reasons.append('destination_scope_mismatch')
            return TrustProfile(scope=expected_scope)
        if profile.last_verified is None or profile.expires_at is None or not profile.last_verified<=now<profile.expires_at:
            reasons.append('stale_or_unverified_trust')
            return TrustProfile(scope=profile.scope,status=TrustStatus.STALE if profile.expires_at is not None and profile.expires_at<=now else TrustStatus.UNKNOWN)
        return profile
    destination=fresh(destination_trust,scope) or TrustProfile(scope=scope)
    software=fresh(software_version_trust)
    context=SessionContext.model_validate(session) if session is not None else None
    active_session=context is not None and context.created_at<=now<context.expires_at
    assurance=context.identity_assurance if active_session else 'MISSING'
    if assurance=='VERIFIED' and not context.is_verified:
        assurance='UNVERIFIED'
    signals=[]
    if active_session:
        for raw in temporal_signals:
            signal=TemporalSignal.model_validate(raw).model_copy(deep=True)
            if signal.session_id!=context.session_id or not signal.observed_at<=now<signal.expires_at:
                continue
            signal.expires_at=min(signal.expires_at,signal.observed_at+signal_ttl,context.expires_at)
            if signal.expires_at>now:
                signals.append(signal)
    if signals: reasons.append('temporary_sequence_suspicion_not_proof')
    # Trust, software, artifact and temporal fields never compute action_authorized.
    authorized=False
    if policy_decision is not None:
        policy=PolicyDecision.model_validate(policy_decision)
        authorized=policy.decision==Decision.ALLOW and not policy.requires_hold
        reasons.append('explicit_policy_allow' if authorized else 'policy_blocks_or_holds')
    else:
        reasons.append('no_action_authorization')
    return ContextualTrustProfile(scope=scope,destination_trust=destination,software_version_trust=software,
        artifact_integrity=artifact_integrity,identity_assurance=assurance,evidence_coverage=evidence_coverage,
        current_action_risk=current_action_risk,temporal_risk_signals=signals,action_authorized=authorized,change_reasons=reasons)
