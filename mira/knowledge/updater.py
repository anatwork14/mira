"""Atomic incremental publications, immutable checkpoints and scoped dependency caches.

Trusted-owner API, not a scheduler/authentication boundary. Rollback publishes a new
revision and never rewinds cursors or restores revoked evidence. No external I/O.
"""
from dataclasses import asdict, dataclass, field
import hashlib
import json
from mira.retrieval import Evidence, normalize_key


@dataclass(frozen=True)
class KnowledgeRecord:
    evidence: Evidence
    exact_keys: tuple = ()
    entities: tuple = ()
    edges: tuple = ()
    metadata: dict = field(default_factory=dict)


@dataclass(frozen=True)
class UpdateResult:
    version: int
    changed_ids: tuple = ()
    invalidated_cache_keys: tuple = ()
    replayed: bool = False


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)


def checksum(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


class IncrementalUpdater:
    def __init__(self, store):
        self.store = store
        with store._lock:
            store.db.executescript("""
CREATE TABLE IF NOT EXISTS knowledge_metadata(evidence_id TEXT PRIMARY KEY REFERENCES evidence(id) ON DELETE CASCADE, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS knowledge_checkpoints(version INTEGER PRIMARY KEY, payload TEXT NOT NULL, digest TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS knowledge_operations(id TEXT PRIMARY KEY, digest TEXT NOT NULL, result TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS knowledge_cursors(source TEXT PRIMARY KEY, cursor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS knowledge_cache(scope TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, expires_at INTEGER NOT NULL, version INTEGER NOT NULL, PRIMARY KEY(scope,key));
CREATE TABLE IF NOT EXISTS knowledge_cache_deps(scope TEXT NOT NULL, key TEXT NOT NULL, dependency TEXT NOT NULL, signature TEXT NOT NULL, PRIMARY KEY(scope,key,dependency), FOREIGN KEY(scope,key) REFERENCES knowledge_cache(scope,key) ON DELETE CASCADE);
""")
            with store.transaction():
                self._checkpoint()

    def _version(self):
        return self.store.db.execute("SELECT version FROM revision WHERE id=1").fetchone()[0]

    def _snapshot(self):
        db = self.store.db
        evidence=[]
        for row in db.execute("SELECT * FROM evidence ORDER BY id"):
            item=dict(row)
            item['vector'] = item['vector'].hex() if item['vector'] is not None else None
            evidence.append(item)
        return dict(evidence=evidence,
                    entity=[dict(r) for r in db.execute("SELECT * FROM entity ORDER BY key,evidence_id")],
                    edge=[dict(r) for r in db.execute("SELECT * FROM edge ORDER BY src,dst,relation,evidence_id")],
                    metadata=[dict(r) for r in db.execute("SELECT * FROM knowledge_metadata ORDER BY evidence_id")])

    def _checkpoint(self):
        snapshot=self._snapshot()
        self.store.db.execute("INSERT OR IGNORE INTO knowledge_checkpoints VALUES(?,?,?)",(self._version(),encoded(snapshot),checksum(snapshot)))

    def _dependencies(self, ids):
        result={normalize_key('evidence:'+eid) for eid in ids}
        for eid in ids:
            result.update(r[0] for r in self.store.db.execute("SELECT key FROM entity WHERE evidence_id=?",(eid,)))
        return result

    def _invalidate(self, dependencies, scopes):
        db=self.store.db
        affected=set()
        for dep in dependencies:
            affected.update(tuple(r) for r in db.execute("SELECT scope,key FROM knowledge_cache_deps WHERE dependency=?",(dep,)) if '*' in scopes or r[0] in scopes)
        db.executemany("DELETE FROM knowledge_cache WHERE scope=? AND key=?",sorted(affected))
        return tuple(sorted(affected))

    def apply(self, operation_id, records=(), *, revocations=(), cursor=None, expected_cursor=None):
        records, revocations = tuple(records), tuple(sorted(set(revocations)))
        if not operation_id or len(records)>5000 or len(revocations)>5000:
            raise ValueError('invalid update budget/ID')
        ids=[r.evidence.id for r in records]
        if len(set(ids))!=len(ids) or set(ids)&set(revocations):
            raise ValueError('duplicate/conflicting evidence IDs')
        # Materialize and validate the complete operation before any publication.
        payload=[dict(evidence=asdict(r.evidence),exact_keys=sorted({normalize_key(k) for k in r.exact_keys}),
                      entities=sorted({normalize_key(k) for k in r.entities}),edges=sorted((normalize_key(src),relation,normalize_key(dst)) for src,relation,dst in r.edges),metadata=r.metadata) for r in records]
        payload=json.loads(encoded(payload))
        request_digest=checksum(dict(records=payload,revocations=revocations,cursor=cursor,expected_cursor=expected_cursor))
        store=self.store
        with store._lock, store.transaction():
            previous=store.db.execute("SELECT digest,result FROM knowledge_operations WHERE id=?",(operation_id,)).fetchone()
            if previous:
                if previous[0]!=request_digest:
                    raise ValueError('operation ID reused with different content')
                result=json.loads(previous[1])
                return UpdateResult(result['version'],tuple(result['changed_ids']),tuple(tuple(x) for x in result['invalidated_cache_keys']),True)
            if cursor is not None:
                source,value=cursor
                current=store.db.execute("SELECT cursor FROM knowledge_cursors WHERE source=?",(source,)).fetchone()
                if expected_cursor is not None and (current[0] if current else None)!=expected_cursor:
                    raise ValueError('cursor conflict')
            self._checkpoint()
            revoked={r[0] for r in store.db.execute("SELECT id FROM revoked_evidence")}
            if revoked & set(ids):
                raise ValueError('revoked evidence cannot be republished through incremental updates')
            changed=[]
            deps=set()
            scopes=set()
            for record, item in zip(records,payload):
                eid=record.evidence.id
                old=store.db.execute("SELECT payload FROM knowledge_metadata WHERE evidence_id=?",(eid,)).fetchone()
                content=dict(item)
                # Full normalized record retained; dedup never promotes or refreshes timestamps.
                if old and json.loads(old[0])==json.loads(encoded(content)):
                    continue
                scopes.update(r[0] for r in store.db.execute("SELECT scope FROM evidence WHERE id=?",(eid,)))
                scopes.add(record.evidence.scope)
                deps.update(self._dependencies([eid]))
                # Metadata/provenance-only changes retain an identical text embedding.
                previous_vector = store.db.execute('SELECT text,model_id,vector FROM evidence WHERE id=?', (eid,)).fetchone()
                embedder = store.embedder
                reuse = bool(embedder and previous_vector and previous_vector['text'] == record.evidence.text
                             and previous_vector['model_id'] == embedder.model_id and previous_vector['vector'] is not None)
                try:
                    if reuse:
                        store.embedder = None
                    store.ingest(record.evidence,exact_keys=item['exact_keys'],entities=item['entities'],edges=item['edges'])
                finally:
                    store.embedder = embedder
                if reuse:
                    store.db.execute('UPDATE evidence SET model_id=?,vector=? WHERE id=?',
                                     (previous_vector['model_id'], previous_vector['vector'], eid))
                store.db.execute("INSERT INTO knowledge_metadata VALUES(?,?)",(eid,encoded(content)))
                deps.update(self._dependencies([eid]))
                changed.append(eid)
            for eid in revocations:
                if eid in revoked:
                    continue
                scopes.update(r[0] for r in store.db.execute("SELECT scope FROM evidence WHERE id=?",(eid,)))
                deps.update(self._dependencies([eid]))
                store.revoke(eid)
                changed.append(eid)
            if cursor is not None:
                store.db.execute("INSERT OR REPLACE INTO knowledge_cursors VALUES(?,?)",cursor)
            invalidated=self._invalidate(deps,scopes)
            self._checkpoint()
            result=UpdateResult(self._version(),tuple(sorted(changed)),invalidated)
            store.db.execute("INSERT INTO knowledge_operations VALUES(?,?,?)",(operation_id,request_digest,encoded(asdict(result))))
            return result

    def rollback(self, version, *, operation_id):
        store=self.store
        with store._lock, store.transaction():
            operation='rollback:'+operation_id
            previous=store.db.execute("SELECT digest,result FROM knowledge_operations WHERE id=?",(operation,)).fetchone()
            if previous:
                if previous[0]!=str(version):
                    raise ValueError('rollback operation ID conflict')
                result=json.loads(previous[1])
                return UpdateResult(result['version'],tuple(result['changed_ids']),tuple(tuple(x) for x in result['invalidated_cache_keys']),True)
            row=store.db.execute("SELECT payload,digest FROM knowledge_checkpoints WHERE version=?",(version,)).fetchone()
            if not row:
                raise ValueError('unknown checkpoint')
            target=json.loads(row[0])
            if checksum(target)!=row[1]:
                raise ValueError('checkpoint digest mismatch')
            before=self._snapshot()
            revoked={r[0] for r in store.db.execute("SELECT id FROM revoked_evidence")}
            target['evidence']=[e for e in target['evidence'] if e['id'] not in revoked]
            for table in ['entity','edge','metadata']:
                target[table]=[r for r in target[table] if r['evidence_id'] not in revoked]
            def by_id(snapshot):
                return {e['id']:dict(evidence=e,
                        entity=[r for r in snapshot['entity'] if r['evidence_id']==e['id']],
                        edge=[r for r in snapshot['edge'] if r['evidence_id']==e['id']],
                        metadata=[r for r in snapshot['metadata'] if r['evidence_id']==e['id']]) for e in snapshot['evidence']}
            old,new=by_id(before),by_id(target)
            changed={i for i in set(old)|set(new) if old.get(i)!=new.get(i)}
            scopes={e['scope'] for e in before['evidence']+target['evidence'] if e['id'] in changed}
            deps=self._dependencies(changed)
            self._checkpoint()
            store.db.execute("DELETE FROM evidence_fts")
            store.db.execute("DELETE FROM evidence")
            for item in target['evidence']:
                e=dict(item)
                e['vector']=bytes.fromhex(e['vector']) if e['vector'] is not None else None
                store.db.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?,?)",tuple(e[k] for k in ['id','scope','text','source','observed_at','expires_at','verified','model_id','vector']))
                store.db.execute("INSERT INTO evidence_fts VALUES(?,?)",(e['id'],e['text']))
            store.db.executemany("INSERT INTO entity VALUES(?,?,?)",[(r['key'],r['evidence_id'],r['exact']) for r in target['entity']])
            store.db.executemany("INSERT INTO edge VALUES(?,?,?,?)",[(r['src'],r['dst'],r['relation'],r['evidence_id']) for r in target['edge']])
            store.db.executemany("INSERT INTO knowledge_metadata VALUES(?,?)",[(r['evidence_id'],r['payload']) for r in target['metadata']])
            store.db.execute("UPDATE revision SET version=version+1 WHERE id=1")
            deps.update(self._dependencies(changed))
            result=UpdateResult(self._version(),tuple(sorted(changed)),self._invalidate(deps,scopes))
            self._checkpoint()
            store.db.execute("INSERT INTO knowledge_operations VALUES(?,?,?)",(operation,str(version),encoded(asdict(result))))
            return result

    def _dependency_signature(self, dependency, scope):
        if dependency.startswith('evidence:'):
            rows=self.store.db.execute("SELECT id,text,scope,source,observed_at,expires_at,verified,model_id,hex(vector) FROM evidence WHERE id=? AND scope IN (?, '*') ORDER BY id",(dependency.split(':',1)[1],scope)).fetchall()
        else:
            rows=self.store.db.execute("SELECT e.id,e.text,e.scope,e.source,e.observed_at,e.expires_at,e.verified,e.model_id,hex(e.vector) FROM entity n JOIN evidence e ON e.id=n.evidence_id WHERE n.key=? AND e.scope IN (?, '*') ORDER BY e.id",(dependency,scope)).fetchall()
        return checksum([tuple(row) for row in rows])

    def cache_put(self, key, value, *, scope, dependencies, expires_at):
        deps=sorted({normalize_key(d) for d in dependencies})
        if not key or not scope or scope=='*' or not deps or len(deps)>128:
            raise ValueError('scoped cache with dependencies required')
        with self.store._lock, self.store.transaction():
            # A cache may not outlive any evidence it depends upon, including via entity keys.
            bounds=[]
            for dep in deps:
                if dep.startswith('evidence:'):
                    eid=dep.split(':',1)[1]
                    row=self.store.db.execute("SELECT expires_at FROM evidence WHERE id=? AND scope IN (?, '*')",(eid,scope)).fetchone()
                    if row:
                        bounds.append(row[0])
                    elif self.store.db.execute("SELECT 1 FROM revoked_evidence WHERE id=?",(eid,)).fetchone():
                        bounds.append(0)
                else:
                    bounds.extend(r[0] for r in self.store.db.execute("SELECT e.expires_at FROM entity n JOIN evidence e ON e.id=n.evidence_id WHERE n.key=? AND e.scope IN (?, '*') AND e.verified=1",(dep,scope)))
            if bounds:
                expires_at=min(expires_at,*bounds)
            self.store.db.execute("INSERT OR REPLACE INTO knowledge_cache VALUES(?,?,?,?,?)",(scope,key,encoded(value),expires_at,self._version()))
            self.store.db.executemany("INSERT INTO knowledge_cache_deps VALUES(?,?,?,?)",[(scope,key,d,self._dependency_signature(d,scope)) for d in deps])

    def cache_get(self, key, *, scope, now):
        with self.store._lock:
            row=self.store.db.execute("SELECT value FROM knowledge_cache WHERE scope=? AND key=? AND expires_at>?",(scope,key,now)).fetchone()
            if not row:
                return None
            for dep in self.store.db.execute("SELECT dependency,signature FROM knowledge_cache_deps WHERE scope=? AND key=?",(scope,key)):
                if dep[1]!=self._dependency_signature(dep[0],scope):
                    return None
            return json.loads(row[0])


@dataclass(frozen=True)
class FetchResponse:
    """Bounded transport result; an injected fetcher implements HTTPS and timeout limits."""
    status: int
    body: bytes = b""
    etag: str = ""
    cursor: str = ""


@dataclass(frozen=True)
class RefreshResult:
    status: str
    changed_ids: tuple = ()
    revision: int = 0
    next_retry_at: int = 0


class _RegisteredFeedAdapter:
    """Keep independent registered feeds and tenant cursors from sharing evidence IDs."""
    def __init__(self, delegate, source_id, scope):
        self.delegate = delegate
        self.source = 'registered-'+checksum([source_id, scope])

    def parse(self, payload, provenance):
        from dataclasses import replace
        return [replace(record, source=self.source) for record in self.delegate.parse(payload, provenance)]


class ContinuousKnowledgeUpdater:
    """Bounded owner-operated feed synchronization; offline by default.

    Fetchers receive (spec, headers, cursor, timeout, max_bytes) keyword arguments.
    No network call or retry is made without an explicitly supplied fetcher.
    A failed page never advances cursor/ETag or publishes partial evidence.
    """
    def __init__(self, store, registry, *, fetcher=None, offline=True, max_concurrency=2,
                 max_response_bytes=8*1024*1024, max_evidence=20000,
                 max_state_rows=256, history_limit=64, timeout=15, max_backoff=3600):
        import threading
        if any(type(v) is not int or v <= 0 for v in (max_concurrency, max_response_bytes,
               max_evidence, max_state_rows, history_limit, timeout, max_backoff)):
            raise ValueError('positive updater limits required')
        self.store, self.registry, self.fetcher, self.offline = store, registry, fetcher, offline
        self.max_response_bytes, self.max_evidence = max_response_bytes, max_evidence
        self.max_state_rows, self.history_limit = max_state_rows, history_limit
        self.timeout, self.max_backoff = timeout, max_backoff
        self._slots = threading.BoundedSemaphore(max_concurrency)
        self.updater = IncrementalUpdater(store)
        from mira.knowledge.feeds import FeedCache
        self.cache = FeedCache(store)
        with store._lock, store.transaction():
            store.db.execute('CREATE TABLE IF NOT EXISTS continuous_sources(id TEXT PRIMARY KEY, payload TEXT NOT NULL)')

    def _state(self, key):
        row = self.store.db.execute('SELECT payload FROM continuous_sources WHERE id=?', (key,)).fetchone()
        return json.loads(row[0]) if row else dict(etag='', cursor='', digest='', failures=0, next_retry_at=0)

    def _save(self, key, state):
        db = self.store.db
        if not db.execute('SELECT 1 FROM continuous_sources WHERE id=?', (key,)).fetchone():
            if db.execute('SELECT count(*) FROM continuous_sources').fetchone()[0] >= self.max_state_rows:
                raise ValueError('source state storage budget exceeded')
        db.execute('INSERT OR REPLACE INTO continuous_sources VALUES(?,?)', (key, encoded(state)))

    def refresh(self, source_id, adapter, *, scope, now, reviewed=False, llm_generated=False):
        from mira.knowledge.feeds import FeedCache, FeedProvenance
        if not scope or scope == '*' or len(scope) > 256:
            raise ValueError('concrete ingestion scope required')
        spec = self.registry.get(source_id)
        adapter_type = {'kev': 'cisa-kev', 'epss': 'first-epss'}.get(adapter.source, adapter.source)
        if spec is None or adapter_type != spec.source_type:
            raise ValueError('unknown/mismatched source adapter')
        if self.offline or self.fetcher is None:
            return RefreshResult('OFFLINE')
        if reviewed is not True or llm_generated is not False:
            return RefreshResult('UNREVIEWED')
        if not self._slots.acquire(blocking=False):
            return RefreshResult('BUSY')
        key = encoded([source_id, scope])
        try:
            with self.store._lock:
                before = self._state(key)
                exists = self.store.db.execute('SELECT 1 FROM continuous_sources WHERE id=?', (key,)).fetchone()
                if not exists and self.store.db.execute('SELECT count(*) FROM continuous_sources').fetchone()[0] >= self.max_state_rows:
                    return RefreshResult('STORAGE_LIMIT')
            if now < before['next_retry_at']:
                return RefreshResult('BACKOFF', next_retry_at=before['next_retry_at'])
            headers = {'If-None-Match': before['etag']} if before['etag'] else {}
            try:
                response = self.fetcher(spec=spec, headers=headers, cursor=before['cursor'],
                                        timeout=self.timeout, max_bytes=self.max_response_bytes)
                if (not isinstance(response, FetchResponse) or response.status not in {200, 304}
                        or not isinstance(response.body, bytes) or len(response.body) > self.max_response_bytes
                        or not isinstance(response.etag, str) or not isinstance(response.cursor, str)
                        or len(response.etag) > 1024 or len(response.cursor) > 4096
                        or any(ord(c) < 32 or ord(c) == 127 for c in response.etag)):
                    raise ValueError('invalid fetch response')
                if response.status == 304 and not before['digest']:
                    raise ValueError('304 without cached content')
                digest = hashlib.sha256(response.body).hexdigest() if response.status == 200 else before['digest']
                with self.store._lock, self.store.transaction():
                    if self._state(key) != before:
                        return RefreshResult('SUPERSEDED')
                    result = None
                    if response.status == 200 and digest != before['digest']:
                        provenance = FeedProvenance(spec.official_endpoint, spec.license, now,
                                                    now+spec.freshness_ttl_seconds, etag=response.etag, scope=scope)
                        registered_adapter = _RegisteredFeedAdapter(adapter, source_id, scope)
                        parsed = registered_adapter.parse(response.body, provenance)
                        if len(parsed) > 5000:
                            raise ValueError('feed batch budget exceeded')
                        count = self.store.db.execute('SELECT count(*) FROM evidence').fetchone()[0]
                        existing = {r[0] for r in self.store.db.execute('SELECT id FROM evidence')}
                        if count + len({r.evidence_id for r in parsed} - existing) > self.max_evidence:
                            raise ValueError('evidence storage budget exceeded')
                        # Stable operation keys include the source cursor and payload, not wall-clock time.
                        op = 'continuous:'+checksum([source_id, scope, before['cursor'], response.cursor, digest])
                        result = self.cache.ingest(registered_adapter, response.body, provenance,
                                    operation_id=op, reviewed=True,
                                    cursor=None)  # Scope-aware cursor/ETag saved in this same transaction.
                    state = dict(etag=response.etag or before['etag'],
                                 cursor=response.cursor or before['cursor'], digest=digest,
                                 failures=0, next_retry_at=0)
                    self._save(key, state)
                    # Bound retained checkpoint/operation history; rollback only to retained revisions.
                    self.store.db.execute('DELETE FROM knowledge_checkpoints WHERE version NOT IN (SELECT version FROM knowledge_checkpoints ORDER BY version DESC LIMIT ?)', (self.history_limit,))
                    self.store.db.execute('DELETE FROM knowledge_operations WHERE id NOT IN (SELECT id FROM knowledge_operations ORDER BY rowid DESC LIMIT ?)', (self.history_limit,))
                    version = self.updater._version()
                self.registry.mark_success(source_id, now=now)
                return RefreshResult('UPDATED' if result and result.changed_ids else 'UNCHANGED',
                                     result.changed_ids if result else (), version)
            except Exception:
                # Fixed failure codes only; never retain exceptions, credentials or response text.
                with self.store._lock, self.store.transaction():
                    current = self._state(key)
                    if current == before:
                        failures = min(before['failures']+1, 20)
                        retry = now + min(self.max_backoff, 2**failures)
                        try:
                            self._save(key, dict(before, failures=failures, next_retry_at=retry))
                        except ValueError:
                            return RefreshResult('STORAGE_LIMIT')
                    else:
                        retry = current['next_retry_at']
                self.registry.mark_failure(source_id)
                return RefreshResult('FAILED', next_retry_at=retry)
        finally:
            self._slots.release()
