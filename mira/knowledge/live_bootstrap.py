"""Operational knowledge bootstrap & live lookup helpers (Final Product Integration).

Connects ReviewedSoftwareCatalog (130 products, 137 relationships, 32 EN+VI guidance cards),
curated synthetic fixtures, and optional LocalE5 embeddings to the live KnowledgeStore
without inventing unverified trust or official URLs.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlsplit

from mira.contracts import SecurityEvidence
from mira.enterprise.catalog import ReviewedSoftwareCatalog
from mira.knowledge.ingestor import KnowledgeIngestor, synthetic_fixtures
from mira.retrieval import Evidence, KnowledgeStore, normalize_key

DEFAULT_E5_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
DEFAULT_TTL_SECONDS = 86400 * 30


def try_init_local_e5(
    model_path: Optional[str],
    *,
    revision: str = DEFAULT_E5_REVISION,
    embedding_endpoint: Optional[str] = None,
):
    """Initialize RemoteE5 (if internal service healthy) or LocalE5 when available."""
    import os

    endpoint = embedding_endpoint or os.environ.get("MIRA_EMBEDDING_ENDPOINT")
    if endpoint:
        try:
            from mira.embedding import RemoteE5

            client = RemoteE5(endpoint, revision=revision)
            for _ in range(30):
                h = client.health()
                if h and h.get("status") == "ok" and h.get("model_revision") == revision:
                    return client
                time.sleep(0.5)
        except Exception:
            pass
    if not model_path or not Path(model_path).is_dir():
        return None
    try:
        from mira.embedding import LocalE5

        return LocalE5(model_path, revision=revision)
    except (ImportError, OSError, RuntimeError, ValueError):
        return None


def bootstrap_operational_knowledge(
    store: KnowledgeStore,
    *,
    now: Optional[int] = None,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    selective_embeddings: bool = True,
) -> dict[str, int]:
    """Idempotently populate KnowledgeStore with reviewed fixtures + ReviewedSoftwareCatalog."""
    now_ts = int(time.time()) if now is None else int(now)
    expires_at = now_ts + ttl_seconds
    ingestor = KnowledgeIngestor(store)

    existing_synth = store.db.execute(
        "SELECT COUNT(*) FROM evidence WHERE id LIKE 'synthetic-%'"
    ).fetchone()[0]
    synth_added = 0
    if existing_synth < 5:
        for rec in synthetic_fixtures(now_ts):
            ingestor.ingest(rec, reviewed=True)
            synth_added += 1

    existing_cat = store.db.execute(
        "SELECT COUNT(*) FROM evidence WHERE id LIKE 'catalog:%'"
    ).fetchone()[0]
    sw_added = 0
    guidance_added = 0
    if existing_cat < 162:
        catalog = ReviewedSoftwareCatalog(observed_at=now_ts, expires_at=expires_at)
        try:
            for sw in catalog.export_public(now=now_ts):
                eid = f"catalog:{sw['entity_id']}"
                slug = sw["entity_id"].split(":", 1)[1]
                official_url = sw.get("official_url")
                exact_keys = [sw["entity_id"]]
                edges = [(sw["entity_id"], "PUBLISHED_BY", sw["publisher_id"])]
                if official_url:
                    url_key = f"url:{official_url}"
                    exact_keys.append(url_key)
                    host = urlsplit(official_url).hostname
                    if host:
                        exact_keys.append(f"domain:{host}")
                    edges.append((url_key, "OFFICIAL_SOURCE_FOR", sw["entity_id"]))
                fact = (
                    f"{sw['name']} ({sw['entity_id']}) category={sw['category']} "
                    f"publisher={sw['publisher_id']} official_url={official_url or 'UNREVIEWED'} "
                    f"approved={sw['approved']}"
                )
                store.ingest(
                    Evidence(
                        id=eid,
                        scope="*",
                        text=fact,
                        source=sw["source"],
                        observed_at=now_ts,
                        expires_at=expires_at,
                        verified=True,
                    ),
                    exact_keys=exact_keys,
                    entities=[sw["entity_id"], sw["publisher_id"]],
                    edges=edges,
                    embed=not selective_embeddings,
                )
                sw_added += 1

            for gid, g in catalog._guidance.items():
                eid = f"catalog:guidance:{gid}"
                store.ingest(
                    Evidence(
                        id=eid,
                        scope="*",
                        text=f"[{g.language}] {g.topic}: {g.text}",
                        source=g.source,
                        observed_at=now_ts,
                        expires_at=expires_at,
                        verified=True,
                    ),
                    exact_keys=[f"policy:guidance-{g.topic}"],
                )
                guidance_added += 1
        finally:
            catalog.close()

    rev = store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0]
    backfilled = 0
    if store.embedder is not None:
        from mira.retrieval import pack, unit

        rows = store.db.execute(
            "SELECT id, text FROM evidence WHERE (id LIKE 'synthetic-%' OR id LIKE 'catalog:guidance:%') AND (vector IS NULL OR model_id IS NULL)"
        ).fetchall()
        for row in rows:
            vec = pack(unit(store.embedder.encode(row["text"], query=False)))
            with store.transaction():
                store.db.execute(
                    "UPDATE evidence SET model_id=?, vector=? WHERE id=?",
                    (store.embedder.model_id, vec, row["id"]),
                )
            backfilled += 1
    return {
        "knowledge_revision": int(rev),
        "synthetic_added": synth_added,
        "software_added": sw_added,
        "guidance_added": guidance_added,
        "embeddings_backfilled": backfilled,
    }


def list_catalog_passports(*, now: Optional[int] = None) -> list[dict[str, Any]]:
    """Return reviewed software catalog entries formatted for /api/software."""
    now_ts = int(time.time()) if now is None else int(now)
    catalog = ReviewedSoftwareCatalog(observed_at=now_ts, expires_at=now_ts + 3600)
    try:
        items = []
        for sw in catalog.export_public(now=now_ts):
            items.append(
                {
                    "software_id": sw["entity_id"],
                    "name": sw["name"],
                    "publisher": sw["publisher_id"].replace("publisher:", "", 1),
                    "category": sw["category"],
                    "official_url": sw.get("official_url"),
                    "source": sw["source"],
                    "edition": sw["edition"],
                    "approved": sw["approved"],
                    "authorization": sw["authorization"],
                }
            )
        return items
    finally:
        catalog.close()


def query_trust_evidence(
    store: Optional[KnowledgeStore],
    origin_or_url: str,
    *,
    now: Optional[int] = None,
) -> list[SecurityEvidence]:
    """Retrieve exact, valid KnowledgeStore evidence for an origin/host without LLM/E5 calls."""
    if store is None or not origin_or_url:
        return []
    now_ts = int(time.time()) if now is None else int(now)
    candidate = origin_or_url if "://" in origin_or_url else f"https://{origin_or_url}"
    parsed = urlsplit(candidate)
    host = (parsed.hostname or "").lower()
    if not host or host == "unknown":
        return []

    keys: list[str] = []
    for raw_k in (f"domain:{host}", f"origin:{parsed.scheme}://{parsed.netloc}"):
        try:
            keys.append(normalize_key(raw_k))
        except ValueError:
            pass
    if not keys:
        return []

    res = store.search(
        query="",
        keys=keys,
        scope="demo",
        mode="exact",
        top_k=5,
        now=now_ts,
    )
    kv = int(res.get("version") or 0)
    records: list[SecurityEvidence] = []
    for hit in res.get("hits", []):
        text_lower = str(hit.get("text", "")).lower()
        exact_k = " ".join(hit.get("exact_keys", []))
        if "threat:" in exact_k or "malicious" in text_lower:
            signed_val, rel = -0.9, 0.9
        elif "official_url=http" in text_lower:
            # Reviewed official source metadata; single source never alone grants high trust
            signed_val, rel = 0.5, 0.85
        else:
            signed_val, rel = 0.0, 0.5
        records.append(
            SecurityEvidence(
                evidence_id=hit["id"],
                scope=host or origin_or_url,
                source=hit["source"],
                source_reference=f"knowledge:{hit['id']}",
                observed_at=int(hit["observed_at"]),
                expires_at=int(hit["expires_at"]),
                verification_state="verified",
                signed_value=signed_val,
                reliability=rel,
                severity_weight=1.0,
                normalized_fact=hit["text"],
                knowledge_version=kv,
            )
        )
    return records


def query_hybrid_trust_evidence(
    store: Optional[KnowledgeStore],
    origin_or_url: str,
    query_text: str = "",
    *,
    now: Optional[int] = None,
) -> tuple[list[SecurityEvidence], list[dict[str, Any]], int]:
    """Retrieve Hybrid GraphRAG evidence for trust assessment and expose full provenance."""
    if store is None or not origin_or_url:
        return [], [], 0
    now_ts = int(time.time()) if now is None else int(now)
    candidate = origin_or_url if "://" in origin_or_url else f"https://{origin_or_url}"
    parsed = urlsplit(candidate)
    host = (parsed.hostname or "").lower()
    keys: list[str] = []
    if host and host != "unknown":
        for raw_k in (f"domain:{host}", f"origin:{parsed.scheme}://{parsed.netloc}"):
            try:
                keys.append(normalize_key(raw_k))
            except ValueError:
                pass
    search_q = f"{host} {query_text}".strip()
    res = store.search(
        query=search_q,
        keys=keys,
        scope=host or "demo",
        mode="hybrid_graph",
        top_k=5,
        now=now_ts,
    )
    if not res.get("hits") and host:
        res = store.search(
            query=search_q,
            keys=keys,
            scope="demo",
            mode="hybrid_graph",
            top_k=5,
            now=now_ts,
        )
    kv = int(res.get("version") or 0)
    records: list[SecurityEvidence] = []
    provenance: list[dict[str, Any]] = []
    for hit in res.get("hits", []):
        text_lower = str(hit.get("text", "")).lower()
        exact_list = [str(k).lower() for k in hit.get("exact_keys", [])]
        exact_k = " ".join(exact_list)
        host_matched = bool(host and any(k in exact_list for k in (f"domain:{host}", f"origin:{parsed.scheme}://{parsed.netloc}")))
        if host_matched and (
            "threat:" in exact_k
            or any(w in text_lower for w in ("malicious", "malware", "phishing", "exfil", "severity=critical", "severity=high", "vulnerable", "revoked"))
        ):
            signed_val, rel, ver_state = -0.9, 0.9, "verified"
        elif host_matched and ("official_url=http" in text_lower or "legitimate" in text_lower):
            signed_val, rel, ver_state = 0.5, 0.85, "verified"
        else:
            # Semantic/guidance hits without exact host match must never inflate domain trust
            signed_val, rel, ver_state = 0.0, 0.3, "unverified"
        records.append(
            SecurityEvidence(
                evidence_id=hit["id"],
                scope=host or origin_or_url,
                source=hit["source"],
                source_reference=f"knowledge:{hit['id']}",
                observed_at=int(hit["observed_at"]),
                expires_at=int(hit["expires_at"]),
                verification_state=ver_state,
                signed_value=signed_val,
                reliability=rel,
                severity_weight=1.0,
                normalized_fact=hit["text"],
                knowledge_version=kv,
            )
        )
        provenance.append({
            "evidence_id": hit["id"],
            "source": hit["source"],
            "verification_state": ver_state,
            "host_matched": host_matched,
            "retrieval_channel": hit.get("channel", "hybrid_graph"),
            "score": round(float(hit.get("score", 0.0)), 4),
            "knowledge_version": kv,
        })
    return records, provenance, kv
