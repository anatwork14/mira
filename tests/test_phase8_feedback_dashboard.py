"""Tests for Phase 8 Security Feedback (K09) and Knowledge Management Dashboard (K10)."""
from fastapi.testclient import TestClient

from mira.contracts import FeedbackState, FeedbackType
from mira.dashboard.app import DashboardState, create_app
from mira.knowledge.feedback import SecurityFeedbackStore


def test_feedback_store_sanitizes_and_audits(tmp_path):
    store = SecurityFeedbackStore(tmp_path / "feedback.db")
    fb = store.submit(
        feedback_type=FeedbackType.FALSE_POSITIVE,
        target_scope="domain:docs.local",
        reason="Benign docs, key AKIAIOSFODNN7EXAMPLE must be redacted",
        submitted_by="alice",
        knowledge_revision=3,
        now=100,
    )
    assert fb.state == FeedbackState.PENDING_REVIEW
    assert "AKIAIOSFODNN7EXAMPLE" not in fb.reason

    reviewed = store.review(
        fb.feedback_id,
        reviewer="sec-lead",
        decision=FeedbackState.ACCEPTED,
        review_reason="Confirmed benign internal docs",
        knowledge_revision=4,
        now=200,
    )
    assert reviewed is not None
    assert reviewed.state == FeedbackState.ACCEPTED
    assert reviewed.previous_state == "PENDING_REVIEW"
    assert reviewed.new_state == "ACCEPTED"
    assert reviewed.reviewer == "sec-lead"
    store.close()


def test_dashboard_k10_and_admin_auth(tmp_path):
    store = SecurityFeedbackStore(tmp_path / "feedback.db")
    state = DashboardState(
        admin_token="operator-secret-token",
        get_knowledge_sources=lambda: [{"source_id": "osv-dev", "authority_weight": 0.9}],
        get_knowledge_packs=lambda: [{"pack_id": "mira.demo", "version": "1.0.0", "status": "ACTIVE"}],
        revoke_pack=lambda pid, ver, reason: {"pack_id": pid, "status": "REVOKED", "reason": reason},
        get_exposures=lambda: [{"finding_id": "exp-1", "classification": "CONFIRMED_APPLICABLE"}],
        get_knowledge_health=lambda: {"entity_count": 12, "knowledge_revision": 4},
        get_feedback=lambda: [f.model_dump(mode="json") for f in store.list_feedback()],
        submit_feedback=lambda d: store.submit(
            feedback_type=FeedbackType(d["feedback_type"]),
            target_scope=d["target_scope"],
            reason=d["reason"],
            submitted_by=d.get("submitted_by", "operator"),
        ).model_dump(mode="json"),
        review_feedback=lambda fid, d: (
            (lambda res: {"found": True, **res.model_dump(mode="json")} if res else {"found": False})(
                store.review(fid, reviewer=d["reviewer"], decision=FeedbackState(d["decision"]), review_reason=d.get("review_reason", ""))
            )
        ),
    )
    client = TestClient(create_app(state))

    assert client.get("/api/knowledge/sources").json()["sources"][0]["source_id"] == "osv-dev"
    assert client.get("/api/knowledge/packs").json()["packs"][0]["pack_id"] == "mira.demo"
    assert client.get("/api/knowledge/exposures").json()["exposures"][0]["finding_id"] == "exp-1"
    assert client.get("/api/knowledge/health").json()["knowledge_revision"] == 4

    fb_res = client.post("/api/feedback", json={"feedback_type": "FALSE_POSITIVE", "target_scope": "domain:docs.local", "reason": "Confirmed clean"}).json()
    fid = fb_res["feedback_id"]

    # Unauthorized mutation rejected
    assert client.post(f"/api/feedback/{fid}/review", json={"reviewer": "admin", "decision": "ACCEPTED"}).status_code == 401
    assert client.post("/api/knowledge/packs/revoke", json={"pack_id": "mira.demo"}).status_code == 401

    # Authorized mutation succeeds
    ok_rev = client.post(
        f"/api/feedback/{fid}/review",
        headers={"X-MIRA-Admin-Token": "operator-secret-token"},
        json={"reviewer": "admin", "decision": "ACCEPTED", "review_reason": "Verified"},
    )
    assert ok_rev.status_code == 200
    assert ok_rev.json()["state"] == "ACCEPTED"

    ok_pack = client.post(
        "/api/knowledge/packs/revoke",
        headers={"X-MIRA-Admin-Token": "operator-secret-token"},
        json={"pack_id": "mira.demo", "reason": "compromised"},
    )
    assert ok_pack.status_code == 200
    assert ok_pack.json()["status"] == "REVOKED"
    store.close()
