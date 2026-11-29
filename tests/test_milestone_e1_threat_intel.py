"""Tests for Milestone E.1 Threat Feed Ingestion (F03/F04), Unknown Risk (F05), and Privacy Canaries (F10)."""
from __future__ import annotations

import time
import pytest

from mira.contracts import Direction, InspectionStatus, SecurityObservation, TrafficFeatures
from mira.knowledge.threat_feed import (
    FeedIndicator,
    ThreatFeedIngestor,
    is_shared_hosting_domain,
    match_applicability,
)
from mira.policy.engine import PolicyEngine, sanitize_for_retrieval
from mira.retrieval import KnowledgeStore


def test_threat_feed_ingestion_dedup_revocation_and_shared_hosting(tmp_path):
    now = int(time.time())
    ks = KnowledgeStore(str(tmp_path / "kb.db"))
    try:
        ing = ThreatFeedIngestor(ks, max_indicators=10)
        ind_domain = FeedIndicator(
            indicator_id="uh-1",
            provider="urlhaus-cc0",
            indicator_type="domain",
            target_value="malware-drop.example",
            severity="high",
            summary="Malware payload host",
            first_seen=now - 60,
            last_seen=now,
            expires_at=now + 3600,
        )
        ind_shared = FeedIndicator(
            indicator_id="uh-shared",
            provider="urlhaus-cc0",
            indicator_type="domain",
            target_value="tenant.github.io",
            severity="high",
            summary="Shared hosting domain-wide must be rejected",
            first_seen=now - 60,
            last_seen=now,
            expires_at=now + 3600,
        )
        res = ing.ingest_batch([ind_domain, ind_shared], now=now)
        assert res["added"] == 1
        assert res["rejected"] == 1  # shared hosting domain-wide rejected

        # Dedup on repeat
        res2 = ing.ingest_batch([ind_domain], now=now)
        assert res2["deduped"] == 1

        # Strict applicability: no parent-domain or subdomain inheritance
        assert match_applicability(ind_domain, host="malware-drop.example") is True
        assert match_applicability(ind_domain, host="sub.malware-drop.example") is False
        assert is_shared_hosting_domain("user.github.io") is True

        # Revocation removes active evidence
        ing.revoke("uh-1")
        hits = ks.search(query="malware-drop.example", keys=["domain:malware-drop.example"], scope="malware-drop.example", mode="exact", now=now)["hits"]
        assert hits == []
    finally:
        ks.close()


def test_unknown_destination_risk_holds_phishing_not_benign():
    engine = PolicyEngine()
    # Benign unknown GET -> ALLOW
    benign_obs = SecurityObservation(
        flow_id="f1",
        direction=Direction.REQUEST,
        features=TrafficFeatures(
            flow_id="f1",
            direction=Direction.REQUEST,
            scheme="https",
            port=443,
            canonical_host="new-blog.example",
            canonical_origin="https://new-blog.example",
            http_method="GET",
            path_summary="/posts/hello",
            inspection_status=InspectionStatus.INSPECTED,
        ),
    )
    assert engine.evaluate(benign_obs).decision.value == "ALLOW"

    # Multi-signal unknown phishing POST -> WARN (requires_hold=True)
    phish_obs = SecurityObservation(
        flow_id="f2",
        direction=Direction.REQUEST,
        features=TrafficFeatures(
            flow_id="f2",
            direction=Direction.REQUEST,
            scheme="https",
            port=443,
            canonical_host="evil-phish.local",
            canonical_origin="https://evil-phish.local",
            http_method="POST",
            path_summary="/login",
            inspection_status=InspectionStatus.INSPECTED,
        ),
    )
    dec = engine.evaluate(phish_obs)
    assert dec.decision.value == "WARN"
    assert dec.requires_hold is True
    assert "WARN_UNKNOWN_DESTINATION_RISK" in dec.reason_codes


def test_privacy_canary_stripped_before_retrieval():
    raw = "Authorization: Bearer eyJabc1234567890.def1234567890.ghi1234567890 user@corp.example MIRA_CANARY_9911"
    cleaned = sanitize_for_retrieval(raw)
    assert "eyJabc" not in cleaned
    assert "user@corp.example" not in cleaned
    assert "MIRA_CANARY_9911" not in cleaned
