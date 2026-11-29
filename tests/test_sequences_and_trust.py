import pytest
from mira.ai.sequences import SequenceDetector
from mira.ai.contextual_trust import build_contextual_trust
from mira.contracts import (ObservationEvent, Direction, Decision, TrustProfile, TrustStatus, SessionContext,
                            PolicyDecision, TemporalSignal, AssessmentLabel)


def event(id,at=100,session='s',**kw):
    args=dict(event_id=id,flow_id=id,session_id=session,node_type='REQUEST',canonical_host='demo.example',observed_at=at,expires_at=1000)
    args.update(kw)
    return ObservationEvent(**args)


def test_inbound_to_sensitive_transfer_and_isolation():
    d=SequenceDetector()
    assert not d.observe(event('a',direction=Direction.RESPONSE,reason_codes=['PROMPT_INJECTION']),now=100)
    assert not d.observe(event('b',at=101,session='other',direction=Direction.REQUEST,reason_codes=['SENSITIVE_TRANSFER']),now=101)
    signals=d.observe(event('c',at=102,direction=Direction.REQUEST,reason_codes=['SENSITIVE_TRANSFER']),now=102)
    assert len(signals)==1 and signals[0].pattern_id=='INBOUND_TO_SENSITIVE_TRANSFER'
    assert signals[0].evidence_flow_ids==['a','c'] and 'does not establish causality' in signals[0].summary
    assert not d.observe(event('later',at=400),now=400)


def test_proximity_alone_and_same_flow_are_not_patterns():
    d=SequenceDetector()
    for i in range(10): assert not d.observe(event(str(i),at=100+i),now=100+i)
    d=SequenceDetector()
    d.observe(event('a',flow_id='same',direction=Direction.RESPONSE,reason_codes=['PHISHING']),now=100)
    assert not d.observe(event('b',at=101,flow_id='same',direction=Direction.REQUEST,reason_codes=['SENSITIVE_TRANSFER']),now=101)


@pytest.mark.parametrize('pattern,node,tag,threshold',[
    ('REPEATED_POLICY_VIOLATIONS','DECISION',None,3),
    ('RAPID_UNSEEN_DESTINATIONS','DESTINATION','UNSEEN_DESTINATION',4),
    ('REPEATED_SUSPICIOUS_REDIRECTS','RESPONSE','SUSPICIOUS_REDIRECT',3),
])
def test_repeated_patterns(pattern,node,tag,threshold):
    d=SequenceDetector()
    for i in range(threshold):
        signals=d.observe(event(str(i),at=100+i,node_type=node,canonical_host=f'{i}.example',reason_codes=[tag] if tag else [],decision=Decision.DENY if not tag else None),now=100+i)
    assert pattern in [s.pattern_id for s in signals]


def test_unverified_download_then_network_and_replay():
    d=SequenceDetector()
    a=event('a',node_type='DOWNLOAD',reason_codes=['UNVERIFIED_DOWNLOAD'])
    d.observe(a,now=100); d.observe(a,now=100)
    signals=d.observe(event('b',at=101,reason_codes=['SUSPICIOUS_NETWORK']),now=101)
    assert signals[0].pattern_id=='DOWNLOAD_TO_SUSPICIOUS_NETWORK'
    with pytest.raises(ValueError): d.observe(a.model_copy(update={'canonical_host':'other'}),now=101)
    assert not d.observe(event('expired',at=90,expires_at=99),now=101)
    assert not d.observe(event('future',at=200),now=101)


def trust(scope):
    return TrustProfile(scope=scope,trust_score=99,status=TrustStatus.HIGHER_OBSERVED_TRUST,last_verified=1,expires_at=2000,evidence_coverage=1)


def session():
    return SessionContext(session_id='s',identity_assurance='VERIFIED',is_verified=True,created_at=1,expires_at=2000)


def test_separate_dimensions_and_no_implicit_authorization():
    result=build_contextual_trust('demo',now=100,destination_trust=trust('demo'),software_version_trust=trust('software:one@1.0'),
        artifact_integrity='MISMATCH',session=session(),evidence_coverage=.4,current_action_risk=AssessmentLabel.SUSPICIOUS)
    assert result.destination_trust.trust_score==99 and result.software_version_trust.trust_score==99
    assert result.artifact_integrity=='MISMATCH' and result.current_action_risk==AssessmentLabel.SUSPICIOUS
    assert result.identity_assurance=='VERIFIED' and result.evidence_coverage==.4 and not result.action_authorized


@pytest.mark.parametrize('decision',[Decision.WARN,Decision.DENY])
def test_policy_hold_never_overridden_by_trust(decision):
    result=build_contextual_trust('demo',now=100,destination_trust=trust('demo'),policy_decision=PolicyDecision(decision=decision,direction=Direction.REQUEST))
    assert not result.action_authorized


def test_only_explicit_policy_authorizes():
    policy=PolicyDecision(decision=Decision.ALLOW,direction=Direction.REQUEST)
    assert build_contextual_trust('demo',now=100,policy_decision=policy).action_authorized
    policy.requires_hold=True
    assert not build_contextual_trust('demo',now=100,policy_decision=policy).action_authorized


def test_signal_ttl_session_scope_and_stale_dimensions():
    signal=TemporalSignal(pattern_id='one',session_id='s',summary='suspicion',observed_at=90,expires_at=1000)
    profile=build_contextual_trust('demo',now=100,destination_trust=trust('other'),session=session(),temporal_signals=[signal],signal_ttl=30)
    assert profile.temporal_risk_signals[0].expires_at==120 and signal.expires_at==1000
    assert profile.destination_trust.trust_score is None
    assert not build_contextual_trust('demo',now=121,session=session(),temporal_signals=[signal],signal_ttl=30).temporal_risk_signals
    assert not build_contextual_trust('demo',now=100,session=session().model_copy(update={'session_id':'other'}),temporal_signals=[signal]).temporal_risk_signals
    assert build_contextual_trust('demo',now=2001,destination_trust=trust('demo'),session=session()).identity_assurance=='MISSING'
