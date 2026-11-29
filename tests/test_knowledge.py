import pytest
from mira.knowledge.ingestor import KnowledgeIngestor, synthetic_fixtures
from mira.retrieval import KnowledgeStore


def test_version_dedup_revoke_and_republish():
    s = KnowledgeStore()
    i = KnowledgeIngestor(s)
    ev = synthetic_fixtures(1)[0]
    a = i.ingest(ev, exact_keys=["domain:login.example"], reviewed=True)
    assert i.ingest(ev, exact_keys=["domain:login.example"], reviewed=True) == a
    assert s.search(scope="demo", keys=["domain:login.example"], mode="exact", now=100)["hits"]
    b = i.revoke(ev.evidence_id)
    assert b > a and i.revoke(ev.evidence_id) == b
    assert not s.search(scope="demo", query="phishing", now=100)["hits"]
    assert i.ingest(ev, reviewed=True) > b
    s.close()


def test_review_and_provenance():
    s = KnowledgeStore()
    i = KnowledgeIngestor(s)
    for ev in synthetic_fixtures(1):
        with pytest.raises(ValueError):
            i.ingest(ev)
        i.ingest(ev, reviewed=True)
    assert len(s.db.execute("SELECT * FROM evidence").fetchall()) == 5
    s.close()


def test_atomic_failed_publication():
    s = KnowledgeStore()
    i = KnowledgeIngestor(s)
    ev = synthetic_fixtures(1)[0].model_copy(update={"normalized_fact": "x"*9000})
    with pytest.raises(ValueError):
        i.ingest(ev, reviewed=True)
    assert not s.db.execute("SELECT * FROM knowledge_history").fetchall()
    s.close()
