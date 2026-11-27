"""Tests for operational knowledge bootstrap and live runtime integration."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi.testclient import TestClient

from mira.contracts import Direction, InspectionStatus, SecurityObservation, TrafficFeatures
from mira.knowledge.live_bootstrap import (
    bootstrap_operational_knowledge,
    list_catalog_passports,
    query_trust_evidence,
    try_init_local_e5,
)
from mira.policy.engine import PolicyEngine
from mira.retrieval import KnowledgeStore
from mira.router import AdaptiveSecurityRouter
from mira.runtime import create_live_dashboard_app


def test_bootstrap_idempotent_and_counts(tmp_path: Path) -> None:
    db_path = tmp_path / "knowledge.db"
    store = KnowledgeStore(str(db_path))
    try:
        first = bootstrap_operational_knowledge(store, now=1_700_000_000)
        assert first["synthetic_added"] == 5
        assert first["software_added"] == 130
        assert first["guidance_added"] == 32
        ev_cnt = store.db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]
        edge_cnt = store.db.execute("SELECT COUNT(*) FROM edge").fetchone()[0]
        assert ev_cnt == 167
        assert edge_cnt == 137

        second = bootstrap_operational_knowledge(store, now=1_700_000_010)
        assert second["synthetic_added"] == 0
        assert second["software_added"] == 0
        assert second["guidance_added"] == 0
    finally:
        store.close()


def test_query_trust_evidence_and_fast_path(tmp_path: Path) -> None:
    db_path = tmp_path / "knowledge.db"
    store = KnowledgeStore(str(db_path))
    try:
        bootstrap_operational_knowledge(store, now=1_700_000_000)
        ev = query_trust_evidence(store, "https://www.python.org", now=1_700_000_005)
        assert len(ev) == 1
        assert ev[0].evidence_id == "catalog:software:python"
        assert query_trust_evidence(store, "https://unknown.invalid", now=1_700_000_005) == []

        router = AdaptiveSecurityRouter(
            policy_engine=PolicyEngine(),
            knowledge_store=store,
            trust_evidence_provider=lambda origin: query_trust_evidence(store, origin, now=1_700_000_005),
        )
        obs = SecurityObservation(
            flow_id="f-fast-1",
            direction=Direction.REQUEST,
            features=TrafficFeatures(
                flow_id="f-fast-1",
                direction=Direction.REQUEST,
                scheme="https",
                port=443,
                canonical_host="www.python.org",
                canonical_origin="https://www.python.org",
                http_method="GET",
                path_summary="/downloads/",
                inspection_status=InspectionStatus.INSPECTED,
                sanitized_excerpt="",
            ),
            exact_keys=["domain:www.python.org"],
        )
        res = router.route(obs, now=1_700_000_005)
        assert res.path_taken == "fast"
        assert res.model_invoked is False
        assert "catalog:software:python" in res.decision.evidence_ids
        assert res.decision.knowledge_version > 0
    finally:
        store.close()


def test_dashboard_live_endpoints_and_catalog(tmp_path: Path) -> None:
    tel_path = tmp_path / "telemetry.db"
    kb_path = tmp_path / "knowledge.db"
    app = create_live_dashboard_app(
        telemetry_db_path=str(tel_path),
        knowledge_db_path=str(kb_path),
        e5_model_path=None,
    )
    client = TestClient(app)

    health = client.get("/api/knowledge/health").json()
    assert health["active_evidence_count"] == 167
    assert health["relationship_count"] == 137
    assert health["entity_count"] > 0

    sw = client.get("/api/software").json()
    assert sw["count"] == 130
    assert len(list_catalog_passports()) == 130

    search = client.post(
        "/api/knowledge/search",
        json={"query": "python", "keys": ["software:python"], "scope": "demo", "mode": "hybrid_graph", "top_k": 5},
    ).json()
    assert any(h["id"] == "catalog:software:python" for h in search["hits"])


def test_try_init_local_e5_graceful_fallback() -> None:
    assert try_init_local_e5(None) is None
    assert try_init_local_e5("/nonexistent/e5/path") is None


def test_p1_explicit_modes_and_degraded_reason(tmp_path: Path) -> None:
    db_path = tmp_path / "knowledge.db"
    store = KnowledgeStore(str(db_path))
    try:
        bootstrap_operational_knowledge(store, now=1_700_000_000, selective_embeddings=True)
        res = store.search(
            query="verify download signature",
            keys=["software:python"],
            scope="demo",
            mode="hybrid_graph",
            top_k=5,
            now=1_700_000_005,
        )
        assert res["requested_mode"] == "hybrid_graph"
        assert res["effective_mode"] == "exact_lexical_graph"
        assert res["semantic_status"] == "unavailable"
        assert res["embedding_invoked"] is False
        assert res["degraded_reason"] == "EMBEDDING_RUNTIME_UNAVAILABLE"

        sem_res = store.search(
            query="verify download signature",
            scope="demo",
            mode="semantic",
            top_k=3,
            now=1_700_000_005,
        )
        assert sem_res["requested_mode"] == "semantic"
        assert sem_res["effective_mode"] == "unavailable"
        assert sem_res["degraded_reason"] == "EMBEDDING_RUNTIME_UNAVAILABLE"
    finally:
        store.close()
