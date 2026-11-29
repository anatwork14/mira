"""Operational Threat Intelligence Feed Ingestion & Strict Applicability (F03 / F04).

Separates:
- verified: operator-reviewed or multi-source confirmed indicators
- source_reported: external feed entries (URLhaus CC0, CISA KEV, OSV CC-BY-4.0)
- local_observation / model_assessment / authorization_state

Enforces strict applicability boundaries:
- Exact URL, exact origin, explicit domain, software version, artifact hash, publisher, tool revision
- Prevents inheritance across parent domains <-> unrelated subdomains or shared-hosting tenants
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional
from urllib.parse import urlsplit

from mira.retrieval import Evidence, KnowledgeStore, normalize_key

SHARED_HOSTING_SUFFIXES: tuple[str, ...] = (
    "github.io",
    "githubusercontent.com",
    "herokuapp.com",
    "workers.dev",
    "pages.dev",
    "netlify.app",
    "vercel.app",
    "s3.amazonaws.com",
    "cloudfront.net",
    "azurewebsites.net",
)

SUPPORTED_FEED_PROVIDERS: dict[str, dict[str, str]] = {
    "urlhaus-cc0": {"license": "CC0-1.0", "category": "malware_url_host"},
    "cisa-kev": {"license": "US-Gov-Public-Domain", "category": "cve_kev"},
    "osv-cc-by-4": {"license": "CC-BY-4.0", "category": "osv_advisory"},
    "nvd-public": {"license": "US-Gov-Public-Domain", "category": "cve_metadata"},
    "mira-reviewed-threat": {"license": "MIT", "category": "reviewed_indicator"},
}


@dataclass(frozen=True)
class FeedIndicator:
    indicator_id: str
    provider: str
    indicator_type: str  # url | origin | domain | cve | software_version | artifact_sha256 | mcp_tool_rev
    target_value: str
    severity: str  # critical | high | medium | low
    summary: str
    first_seen: int
    last_seen: int
    expires_at: int
    evidence_tier: str = "source_reported"  # verified | source_reported
    publisher: Optional[str] = None
    software_version: Optional[str] = None
    artifact_sha256: Optional[str] = None
    tool_revision: Optional[str] = None


def is_shared_hosting_domain(host: str) -> bool:
    h = host.lower().strip(".")
    return any(h == suf or h.endswith("." + suf) for suf in SHARED_HOSTING_SUFFIXES)


def applicability_keys_for_indicator(ind: FeedIndicator) -> list[str]:
    """Build strict exact-match keys preventing shared-hosting or cross-tenant inheritance."""
    val = ind.target_value.strip().lower()
    keys: list[str] = []
    if ind.indicator_type == "url":
        keys.append(normalize_key(f"url:{val}"))
        parsed = urlsplit(val if "://" in val else f"https://{val}")
        if parsed.scheme and parsed.netloc:
            keys.append(normalize_key(f"origin:{parsed.scheme}://{parsed.netloc}"))
            # Only bind domain-wide key if NOT shared hosting
            if parsed.hostname and not is_shared_hosting_domain(parsed.hostname):
                keys.append(normalize_key(f"domain:{parsed.hostname}"))
    elif ind.indicator_type == "origin":
        keys.append(normalize_key(f"origin:{val}"))
    elif ind.indicator_type == "domain":
        if is_shared_hosting_domain(val):
            raise ValueError(f"Shared hosting domain '{val}' requires exact origin or URL scope, not domain-wide inheritance")
        keys.append(normalize_key(f"domain:{val}"))
    elif ind.indicator_type == "cve":
        keys.append(normalize_key(f"cve:{val}"))
    elif ind.indicator_type == "software_version":
        ver = f"@{ind.software_version}" if ind.software_version else ""
        keys.append(normalize_key(f"software:{val}{ver}"))
    elif ind.indicator_type == "artifact_sha256":
        keys.append(normalize_key(f"sha256:{ind.artifact_sha256 or val}"))
    elif ind.indicator_type == "mcp_tool_rev":
        rev = f"@{ind.tool_revision}" if ind.tool_revision else ""
        keys.append(normalize_key(f"mcp_tool:{val}{rev}"))
    else:
        raise ValueError(f"Unsupported indicator_type: {ind.indicator_type}")
    return sorted(set(keys))


def match_applicability(
    indicator: FeedIndicator,
    *,
    url: str = "",
    host: str = "",
    software_id: str = "",
    software_version: str = "",
    artifact_sha256: str = "",
    publisher: str = "",
    tool_revision: str = "",
) -> bool:
    """Strictly verify whether an indicator applies to the evaluated target (F04)."""
    t = indicator.indicator_type
    val = indicator.target_value.strip().lower()
    if t == "url":
        return url.strip().lower() == val
    if t == "origin":
        p = urlsplit(url if "://" in url else f"https://{url}")
        return f"{p.scheme}://{p.netloc}".lower() == val
    if t == "domain":
        h = host.strip().lower()
        if not h or is_shared_hosting_domain(h):
            return False
        # Exact domain match only — never inherit across unrelated subdomains
        return h == val
    if t == "software_version":
        return (software_id.strip().lower() == val) and (
            not indicator.software_version or indicator.software_version == software_version
        )
    if t == "artifact_sha256":
        return bool(artifact_sha256) and artifact_sha256.lower() == (indicator.artifact_sha256 or val)
    if t == "mcp_tool_rev":
        return bool(tool_revision) and indicator.tool_revision == tool_revision
    return False


class ThreatFeedIngestor:
    """Incremental, atomic, bounded, and revocable threat intelligence ingestor (F03)."""

    def __init__(self, store: KnowledgeStore, *, max_indicators: int = 5000) -> None:
        self.store = store
        self.max_indicators = max_indicators
        with store._lock, store.db:
            store.db.execute(
                """CREATE TABLE IF NOT EXISTS threat_feed_meta(
                    indicator_id TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    indicator_type TEXT NOT NULL,
                    target_value TEXT NOT NULL,
                    evidence_tier TEXT NOT NULL,
                    first_seen INTEGER NOT NULL,
                    last_seen INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    digest TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0
                )"""
            )

    def ingest_batch(self, indicators: Iterable[FeedIndicator], *, now: Optional[int] = None) -> dict[str, int]:
        now_ts = int(time.time()) if now is None else int(now)
        added = 0
        deduped = 0
        rejected = 0
        for ind in indicators:
            if ind.provider not in SUPPORTED_FEED_PROVIDERS:
                rejected += 1
                continue
            if ind.first_seen > ind.last_seen or ind.expires_at <= now_ts:
                rejected += 1
                continue
            if ind.evidence_tier not in ("verified", "source_reported"):
                rejected += 1
                continue
            try:
                keys = applicability_keys_for_indicator(ind)
            except ValueError:
                rejected += 1
                continue

            payload = {
                "id": ind.indicator_id,
                "provider": ind.provider,
                "type": ind.indicator_type,
                "target": ind.target_value,
                "severity": ind.severity,
                "tier": ind.evidence_tier,
                "expires_at": ind.expires_at,
                "keys": keys,
            }
            digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
            with self.store._lock:
                cur_count = self.store.db.execute(
                    "SELECT COUNT(*) FROM threat_feed_meta WHERE revoked=0"
                ).fetchone()[0]
                prev = self.store.db.execute(
                    "SELECT digest, revoked FROM threat_feed_meta WHERE indicator_id=?",
                    (ind.indicator_id,),
                ).fetchone()
                if prev and prev[0] == digest and prev[1] == 0:
                    deduped += 1
                    continue
                if not prev and cur_count >= self.max_indicators:
                    # Enforce bounded storage by evicting oldest expired or earliest last_seen
                    self.store.db.execute(
                        "DELETE FROM threat_feed_meta WHERE indicator_id IN "
                        "(SELECT indicator_id FROM threat_feed_meta ORDER BY last_seen ASC LIMIT 1)"
                    )
                fact = (
                    f"[{ind.evidence_tier.upper()}] {ind.provider} {ind.indicator_type}={ind.target_value} "
                    f"severity={ind.severity}: {ind.summary}"
                )
                with self.store.db:
                    self.store.db.execute(
                        """INSERT OR REPLACE INTO threat_feed_meta
                        (indicator_id, provider, indicator_type, target_value, evidence_tier,
                         first_seen, last_seen, expires_at, digest, revoked)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            ind.indicator_id,
                            ind.provider,
                            ind.indicator_type,
                            ind.target_value,
                            ind.evidence_tier,
                            ind.first_seen,
                            ind.last_seen,
                            ind.expires_at,
                            digest,
                        ),
                    )
                    self.store.ingest(
                        Evidence(
                            ind.indicator_id,
                            ind.target_value,
                            fact,
                            ind.provider,
                            ind.last_seen,
                            ind.expires_at,
                        ),
                        exact_keys=keys,
                    )
                added += 1
        rev = self.store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0]
        return {"added": added, "deduped": deduped, "rejected": rejected, "knowledge_revision": rev}

    def revoke(self, indicator_id: str) -> int:
        with self.store._lock, self.store.db:
            self.store.db.execute(
                "UPDATE threat_feed_meta SET revoked=1 WHERE indicator_id=?",
                (indicator_id,),
            )
            self.store.revoke(indicator_id)
            return self.store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0]
