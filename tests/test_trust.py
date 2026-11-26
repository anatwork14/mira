from mira.ai.trust import compute_trust
from mira.contracts import SecurityEvidence


def ev(id="a", source="one", **kw):
    args = dict(evidence_id=id, source=source, observed_at=1, expires_at=2000, normalized_fact="synthetic", signed_value=1)
    args.update(kw)
    return SecurityEvidence(**args)


def test_unknown_and_duplicate_coverage():
    assert compute_trust("demo", [], now=1000).trust_score is None
    assert compute_trust("demo", [ev(), ev()], now=1000).trust_score is None


def test_score_and_override():
    assert compute_trust("demo", [ev(), ev("b", "two")], now=1000).trust_score == 100
    p = compute_trust("demo", [ev(signed_value=-1)], now=1000)
    assert p.override_active and p.trust_score == 0


def test_scope_expiry_revocation():
    assert compute_trust("demo", [ev(expires_at=999)], now=1000).status.value == "STALE"
    for kw in [dict(scope="other"), dict(verification_state="revoked"), dict(observed_at=1500)]:
        assert compute_trust("demo", [ev(**kw)], now=1000).status.value == "UNKNOWN"
