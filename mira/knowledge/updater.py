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
                store.ingest(record.evidence,exact_keys=item['exact_keys'],entities=item['entities'],edges=item['edges'])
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
