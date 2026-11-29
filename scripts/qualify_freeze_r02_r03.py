"""R02 & R03 Verification: Cross-Surface Threat Intel + Privacy Canary Audit Across All Boundaries."""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient
from mira.knowledge.threat_feed import FeedIndicator, ThreatFeedIngestor
from mira.policy.engine import PolicyEngine, sanitize_for_retrieval
from mira.retrieval import KnowledgeStore
from mira.runtime import create_live_dashboard_app


def main() -> int:
    now = int(time.time())
    d = Path(tempfile.mkdtemp(prefix="mira-r02-r03-"))
    tel_db = d / "telemetry.db"
    kb_db = d / "knowledge.db"
    gov_db = d / "governance.db"

    import os
    os.environ["MIRA_TELEMETRY_DB"] = str(tel_db)
    os.environ["MIRA_KNOWLEDGE_DB"] = str(kb_db)
    os.environ["MIRA_GOVERNANCE_DB"] = str(gov_db)
    app = create_live_dashboard_app()
    client = TestClient(app)

    # R03: Synthetic secret & PII canary across /api/lab/assess (retrieval, telemetry, response)
    canary = "MIRA_CANARY_R03_9941"
    aws_canary = "AKIA9988776655443322"
    bearer_canary = "Bearer eyJcanaryheader123456.canarypayload123456.canarysig123456"
    r = client.post("/api/lab/assess", json={
        "url": "https://api.partner.example/upload",
        "http_method": "POST",
        "direction": "REQUEST",
        "body_text": f"token={aws_canary} {bearer_canary} {canary}",
    })
    assert r.status_code == 200
    body_json = json.dumps(r.json())
    assert aws_canary not in body_json, "AWS canary leaked in API response"
    assert "eyJcanaryheader" not in body_json, "Bearer canary leaked in API response"

    sanitized = sanitize_for_retrieval(f"{aws_canary} {bearer_canary} {canary}")
    assert aws_canary not in sanitized and "eyJcanaryheader" not in sanitized and canary not in sanitized

    # Check SQLite + WAL files for raw canaries
    for db_file in d.glob("*.db*"):
        raw_bytes = db_file.read_bytes()
        assert aws_canary.encode() not in raw_bytes, f"AWS canary found in {db_file.name}"
        assert canary.encode() not in raw_bytes, f"Canary found in {db_file.name}"

    # R02: Operational ThreatFeedIngestor -> KnowledgeStore -> /api/lab/assess -> Revocation
    ks = KnowledgeStore(str(kb_db))
    ing = ThreatFeedIngestor(ks)
    ing.ingest_batch([
        FeedIndicator(
            indicator_id="r02-c2",
            provider="urlhaus-cc0",
            indicator_type="domain",
            target_value="r02-c2.example",
            severity="critical",
            summary="R02 cross-surface C2 indicator",
            first_seen=now - 60,
            last_seen=now,
            expires_at=now + 3600,
            evidence_tier="verified",
        )
    ], now=now)
    r_active = client.post("/api/lab/assess", json={"url": "https://r02-c2.example/bin", "http_method": "GET", "direction": "REQUEST", "body_text": ""}).json()
    assert r_active["decision"]["decision"] == "DENY"
    ing.revoke("r02-c2")
    r_rev = client.post("/api/lab/assess", json={"url": "https://r02-c2.example/bin", "http_method": "GET", "direction": "REQUEST", "body_text": ""}).json()
    assert r_rev["decision"]["decision"] == "ALLOW"
    ks.close()

    print(json.dumps({
        "status": "R02_R03_VERIFIED",
        "canary_leaked_in_response": False,
        "canary_leaked_in_sqlite_wal": False,
        "r02_active_decision": r_active["decision"]["decision"],
        "r02_revoked_decision": r_rev["decision"]["decision"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
