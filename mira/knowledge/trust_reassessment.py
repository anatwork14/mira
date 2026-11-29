"""Selective direct-evidence reassessment. Hosting and graph proximity convey no trust.

Only explicit reviewed release/artifact bindings can carry vulnerability findings.
Revocation is permanent. Audit history contains typed IDs and fixed codes only.
"""
import hashlib
import json
import sqlite3
import threading

from mira.contracts import TrustChangeEvent, TrustStatus
from mira.retrieval import normalize_key


class TrustReassessmentEngine:
    def __init__(self, path=':memory:', *, max_evidence=20000, max_bindings=80000, max_events=10000):
        if min(max_evidence, max_bindings, max_events) <= 0:
            raise ValueError('positive storage bounds required')
        self.max_evidence, self.max_bindings, self.max_events = max_evidence, max_bindings, max_events
        self.db = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS reassessment_evidence(
            scope TEXT NOT NULL,id TEXT NOT NULL,observed INTEGER NOT NULL,expires INTEGER NOT NULL,
            verified INTEGER NOT NULL,label TEXT NOT NULL,kind TEXT NOT NULL,revision INTEGER NOT NULL,
            revoked INTEGER NOT NULL DEFAULT 0,claim TEXT NOT NULL,PRIMARY KEY(scope,id));
        CREATE TABLE IF NOT EXISTS evidence_entities(
            scope TEXT NOT NULL,evidence_id TEXT NOT NULL,entity TEXT NOT NULL,
            PRIMARY KEY(scope,evidence_id,entity));
        CREATE INDEX IF NOT EXISTS reassessment_reverse ON evidence_entities(scope,entity,evidence_id);
        CREATE TABLE IF NOT EXISTS reassessed_trust(
            scope TEXT NOT NULL,entity TEXT NOT NULL,status TEXT NOT NULL,PRIMARY KEY(scope,entity));
        CREATE TABLE IF NOT EXISTS trust_changes(
            id TEXT PRIMARY KEY,scope TEXT NOT NULL,entity TEXT NOT NULL,payload TEXT NOT NULL);
        ''')

    def _affected(self, scope, eid):
        return {r[0] for r in self.db.execute('SELECT entity FROM evidence_entities WHERE scope=? AND evidence_id=?', (scope, eid))}

    def _reassess(self, scope, entities, eid, reason, revision, now):
        events = []
        for entity in sorted(entities):
            records = self.db.execute('''SELECT e.* FROM reassessment_evidence e JOIN evidence_entities n
                ON n.scope=e.scope AND n.evidence_id=e.id WHERE n.scope=? AND n.entity=?''', (scope, entity)).fetchall()
            active = [r for r in records if r['verified'] and not r['revoked'] and r['observed'] <= now < r['expires']]
            labels = {r['label'] for r in active}
            claims = {}
            for record in active:
                claims.setdefault(record['claim'], set()).add(record['label'])
            conflict = any({'affected', 'not_affected'} <= values for values in claims.values())
            if conflict or 'positive' in labels and 'concern' in labels:
                status, code = TrustStatus.REVIEW, 'EVIDENCE_CONFLICT'
            elif labels & {'affected', 'concern'}:
                status, code = TrustStatus.HIGH_CONCERN, reason
            elif 'positive' in labels:
                status, code = TrustStatus.HIGHER_OBSERVED_TRUST, reason
            else:
                # Not-affected for one CVE is never broad positive software trust.
                status, code = TrustStatus.UNKNOWN, reason
            previous = self.db.execute('SELECT status FROM reassessed_trust WHERE scope=? AND entity=?', (scope, entity)).fetchone()
            old = TrustStatus(previous[0]) if previous else TrustStatus.UNKNOWN
            self.db.execute('INSERT OR REPLACE INTO reassessed_trust VALUES(?,?,?)', (scope, entity, status.value))
            if old == status:
                continue
            token = json.dumps([scope, entity, eid, revision, now, old.value, status.value], separators=(',', ':'))
            event = TrustChangeEvent(event_id=hashlib.sha256(token.encode()).hexdigest(), scope=scope,
                    previous_status=old, new_status=status, reason_code=code, evidence_id=eid,
                    knowledge_revision=revision, timestamp=now)
            self.db.execute('INSERT OR IGNORE INTO trust_changes VALUES(?,?,?,?)',
                            (event.event_id, scope, entity, event.model_dump_json()))
            events.append(event)
        self.db.execute('DELETE FROM trust_changes WHERE id NOT IN (SELECT id FROM trust_changes ORDER BY rowid DESC LIMIT ?)', (self.max_events,))
        return tuple(events)

    def upsert(self, evidence_id, entities, *, scope, observed_at, expires_at, verified,
               label, now, revision=0, kind='general', claim_id=None):
        entities = {normalize_key(e) for e in entities}
        if (not evidence_id or len(evidence_id) > 512 or not scope or scope == '*'
                or len(entities) > 64 or not entities or type(verified) is not bool
                or kind not in {'general', 'vulnerability'} or label not in {'affected', 'not_affected', 'positive', 'concern'}
                or any(type(v) is not int for v in (observed_at, expires_at, now, revision))
                or not 0 <= observed_at <= now < expires_at or revision < 0):
            raise ValueError('invalid reassessment evidence')
        if kind == 'vulnerability' and (label not in {'affected', 'not_affected'} or
                any(not e.startswith(('release:', 'artifact:')) for e in entities)):
            raise ValueError('vulnerability requires explicit version/artifact identity')
        if kind != 'vulnerability' and label in {'affected', 'not_affected'}:
            raise ValueError('vulnerability labels require version binding')
        claim = normalize_key('cve:'+claim_id.removeprefix('cve:')) if claim_id and kind == 'vulnerability' else evidence_id
        with self._lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                old = self.db.execute('SELECT * FROM reassessment_evidence WHERE scope=? AND id=?', (scope, evidence_id)).fetchone()
                if old and (old['revoked'] or revision < old['revision'] or observed_at < old['observed']):
                    raise ValueError('revoked/out-of-order evidence')
                previous_entities = self._affected(scope, evidence_id)
                if old and revision == old['revision']:
                    previous = (old['observed'], old['expires'], bool(old['verified']), old['label'], old['kind'], old['claim'])
                    current = (observed_at, expires_at, verified, label, kind, claim)
                    if previous != current or previous_entities != entities:
                        raise ValueError('conflicting content at the same revision')
                if not old and self.db.execute('SELECT count(*) FROM reassessment_evidence').fetchone()[0] >= self.max_evidence:
                    raise ValueError('evidence storage bound')
                count = self.db.execute('SELECT count(*) FROM evidence_entities').fetchone()[0]
                if count-len(previous_entities)+len(entities) > self.max_bindings:
                    raise ValueError('binding storage bound')
                self.db.execute('INSERT OR REPLACE INTO reassessment_evidence VALUES(?,?,?,?,?,?,?,?,0,?)',
                    (scope, evidence_id, observed_at, expires_at, int(verified), label, kind, revision, claim))
                self.db.execute('DELETE FROM evidence_entities WHERE scope=? AND evidence_id=?', (scope, evidence_id))
                self.db.executemany('INSERT INTO evidence_entities VALUES(?,?,?)', [(scope, evidence_id, e) for e in sorted(entities)])
                events = self._reassess(scope, previous_entities | entities, evidence_id, 'EVIDENCE_UPDATED', revision, now)
                self.db.execute('COMMIT')
                return events
            except Exception:
                self.db.execute('ROLLBACK')
                raise

    def revoke(self, evidence_id, *, scope, now, revision=None):
        with self._lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                row = self.db.execute('SELECT revision FROM reassessment_evidence WHERE scope=? AND id=?', (scope, evidence_id)).fetchone()
                if not row:
                    raise ValueError('unknown evidence')
                revision = row['revision'] if revision is None else revision
                if type(revision) is not int or revision < row['revision']:
                    raise ValueError('out-of-order revocation')
                self.db.execute('UPDATE reassessment_evidence SET revoked=1,revision=? WHERE scope=? AND id=?', (revision, scope, evidence_id))
                result = self._reassess(scope, self._affected(scope, evidence_id), evidence_id, 'EVIDENCE_REVOKED', revision, now)
                self.db.execute('COMMIT')
                return result
            except Exception:
                self.db.execute('ROLLBACK')
                raise

    def expire(self, *, now):
        with self._lock:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                expired = self.db.execute('SELECT scope,id,revision FROM reassessment_evidence WHERE expires<=? AND revoked=0', (now,)).fetchall()
                result = []
                for scope, eid, revision in expired:
                    result.extend(self._reassess(scope, self._affected(scope, eid), eid, 'EVIDENCE_EXPIRED', revision, now))
                self.db.execute('COMMIT')
                return tuple(result)
            except Exception:
                self.db.execute('ROLLBACK')
                raise

    def status(self, entity, *, scope, now):
        self.expire(now=now)
        with self._lock:
            row = self.db.execute('SELECT status FROM reassessed_trust WHERE scope=? AND entity=?', (scope, normalize_key(entity))).fetchone()
            return TrustStatus(row[0]) if row else TrustStatus.UNKNOWN

    def history(self, *, scope, entity=None):
        with self._lock:
            rows = self.db.execute('SELECT payload FROM trust_changes WHERE scope=? AND (? IS NULL OR entity=?) ORDER BY rowid',
                                   (scope, entity, normalize_key(entity) if entity else None)).fetchall()
            return tuple(TrustChangeEvent.model_validate_json(r[0]) for r in rows)

    def affected_entities(self, evidence_id, *, scope):
        with self._lock:
            return tuple(sorted(self._affected(scope, evidence_id)))

    def close(self):
        self.db.close()
