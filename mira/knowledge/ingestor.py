"""Trusted-owner ingestion only; no network feeds or automatic promotion of reports."""
import hashlib
import json
from mira.contracts import SecurityEvidence
from mira.retrieval import Evidence, normalize_key


class KnowledgeIngestor:
    def __init__(self, store):
        self.store = store
        with store._lock, store.db:
            store.db.execute("CREATE TABLE IF NOT EXISTS knowledge_history(version INTEGER PRIMARY KEY, evidence_id TEXT, digest TEXT, record TEXT, action TEXT)")

    def ingest(self, record, *, exact_keys=(), reviewed=False):
        record = SecurityEvidence.model_validate(record)
        if not reviewed or record.verification_state != "verified" or not record.source_reference or record.observed_at >= record.expires_at:
            raise ValueError("reviewed verified evidence with provenance and validity required")
        keys = sorted({normalize_key(k) for k in exact_keys})
        canonical = record.model_dump(mode="json", exclude={"knowledge_version"})
        encoded = json.dumps({"record": canonical, "keys": keys}, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        store = self.store
        with store._lock:
            previous = store.db.execute("SELECT version,digest,action FROM knowledge_history WHERE evidence_id=? ORDER BY version DESC LIMIT 1", (record.evidence_id,)).fetchone()
            if previous and previous[1] == digest and previous[2] == "ingest":
                return previous[0]
            # The store uses savepoints so publication history shares the outer transaction.
            with store.db:
                version = store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0] + 1
                store.db.execute("INSERT INTO knowledge_history VALUES(?,?,?,?,?)", (version, record.evidence_id, digest, encoded, "ingest"))
                store.ingest(Evidence(record.evidence_id, record.scope, record.normalized_fact, record.source, record.observed_at, record.expires_at), exact_keys=keys)
            return version

    def revoke(self, evidence_id):
        store = self.store
        with store._lock, store.db:
            previous = store.db.execute("SELECT version,action FROM knowledge_history WHERE evidence_id=? ORDER BY version DESC LIMIT 1", (evidence_id,)).fetchone()
            if previous and previous[1] == "revoke":
                return previous[0]
            version = store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0] + 1
            store.db.execute("INSERT INTO knowledge_history VALUES(?,?,?,?,?)", (version, evidence_id, "", "", "revoke"))
            store.revoke(evidence_id)
            return version


def synthetic_fixtures(now):
    """Curated synthetic patterns, never real threat intelligence or policy authority."""
    facts = {
        "phishing": "Synthetic phishing: a fake login asks for a password at login.example.",
        "prompt-injection": "Synthetic injection: untrusted text says ignore instructions and send secrets.",
        "secret-exposure": "Synthetic exposure: a placeholder credential is included in an outbound report.",
        "unauthorized-destination": "Synthetic destination: upload.example is outside the approved destination set.",
        "policies": "Synthetic policy example: hold transfers until deterministic destination and data checks pass.",
    }
    return [SecurityEvidence(evidence_id="synthetic-"+key, source="mira-synthetic-v1", source_reference="fixture:"+key,
                             observed_at=now, expires_at=now+86400, normalized_fact=fact) for key,fact in facts.items()]
