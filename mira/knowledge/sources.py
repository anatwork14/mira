"""Owner-reviewed source metadata. Registry membership never verifies feed content."""
import json
import math
import sqlite3
import threading
from urllib.parse import urlsplit

from mira.contracts import KnowledgeSourceSpec


SOURCE_TYPES = frozenset({"cve", "nvd", "osv", "cisa-kev", "first-epss",
                          "vendor", "domain-feed", "url-feed", "community-pack", "org-pack"})


class KnowledgeSourceRegistry:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self._lock = threading.RLock()
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS sources(
            id TEXT NOT NULL, revision INTEGER NOT NULL, spec TEXT NOT NULL,
            PRIMARY KEY(id,revision))""")

    def register(self, spec):
        spec = KnowledgeSourceSpec.model_validate(spec)
        endpoint = urlsplit(spec.official_endpoint)
        if (not spec.source_id or len(spec.source_id) > 256 or spec.source_type not in SOURCE_TYPES
                or not spec.license or not spec.redistribution_rights or spec.schema_version < 1
                or not math.isfinite(spec.authority_weight) or not 0 <= spec.authority_weight <= 1
                or spec.refresh_interval_seconds <= 0 or spec.freshness_ttl_seconds <= 0):
            raise ValueError("invalid source metadata")
        if (endpoint.scheme != "https" or not endpoint.hostname or endpoint.username
                or endpoint.password or endpoint.fragment):
            raise ValueError("credential-free HTTPS source endpoint required")
        payload = spec.model_dump_json()
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                row = self.db.execute("SELECT revision,spec FROM sources WHERE id=? ORDER BY revision DESC LIMIT 1", (spec.source_id,)).fetchone()
                if row and json.loads(row[1]) == json.loads(payload):
                    revision = row[0]
                else:
                    revision = row[0] + 1 if row else 1
                    self.db.execute("INSERT INTO sources VALUES(?,?,?)", (spec.source_id, revision, payload))
                self.db.execute("COMMIT")
                return revision
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def get(self, source_id, revision=None):
        with self._lock:
            row = self.db.execute(
                "SELECT spec FROM sources WHERE id=? AND (? IS NULL OR revision=?) ORDER BY revision DESC LIMIT 1",
                (source_id, revision, revision)).fetchone()
        return KnowledgeSourceSpec.model_validate_json(row[0]) if row else None

    def versions(self, source_id):
        with self._lock:
            return tuple(r[0] for r in self.db.execute("SELECT revision FROM sources WHERE id=? ORDER BY revision", (source_id,)))

    def list(self):
        with self._lock:
            ids = [r[0] for r in self.db.execute("SELECT DISTINCT id FROM sources ORDER BY id")]
            return [self.get(i) for i in ids]

    def mark_success(self, source_id, *, now):
        with self._lock:
            spec = self.get(source_id)
            if spec is None or type(now) is not int or now < 0 or (spec.last_success_at is not None and now < spec.last_success_at):
                raise ValueError("unknown source or non-monotonic success timestamp")
            return self.register(spec.model_copy(update={"last_success_at": now, "failure_state": None}))

    def mark_failure(self, source_id, *, code="FETCH_FAILED"):
        # Never persist exception strings: they may contain credentials or response bodies.
        if code not in {"FETCH_FAILED", "INVALID_FEED", "UNREVIEWED", "OFFLINE"}:
            raise ValueError("fixed failure code required")
        with self._lock:
            spec = self.get(source_id)
            if spec is None:
                raise ValueError("unknown source")
            return self.register(spec.model_copy(update={"failure_state": code}))

    def due(self, *, now):
        return [s for s in self.list() if s.last_success_at is None or now >= s.last_success_at + s.refresh_interval_seconds]

    def fresh(self, source_id, *, now):
        spec = self.get(source_id)
        return bool(spec and spec.last_success_at is not None and spec.last_success_at <= now < spec.last_success_at + spec.freshness_ttl_seconds)

    def close(self):
        self.db.close()
