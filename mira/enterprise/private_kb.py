"""Organization-private metadata storage; no public export or shared vector index.

The authenticated governance layer supplies tenant/org context. IDs are never
authorization tokens. Reviewed listings/exceptions remain advisory metadata;
this manager never activates policies or grants action permissions.
"""
from contextlib import contextmanager
import json
import re
import sqlite3
import threading
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mira.contracts import OrganizationSpec
from mira.policy.engine import detect_secrets


def _scope(tenant_id, org_id):
    for value in (tenant_id, org_id):
        if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', value) or value.lower() in {'public', 'global'}:
            raise ValueError('concrete tenant and organization IDs required')
    return tenant_id, org_id


class PrivateKnowledgeRecord(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, strict=True)
    record_id: str = Field(min_length=1, max_length=128)
    tenant_id: str
    org_id: str
    entity_id: str = Field(min_length=1, max_length=512)
    kind: Literal['software_whitelist', 'department_policy', 'approved_version',
                  'approved_publisher', 'approved_source', 'reviewed_exception']
    revision: int = Field(default=1, ge=1)
    dept_id: str = Field(default='', max_length=128)
    version: str = Field(default='UNKNOWN', max_length=128)
    publisher_id: str = Field(default='', max_length=256)
    source_reference: str = Field(default='', max_length=1024)
    policy_id: str = Field(default='', max_length=128)
    guidance: str = Field(default='', max_length=2000)
    listed: bool = False
    eligible: bool = False
    approved: bool = False
    identity_verified: bool = False
    technical_assessment: Literal['UNKNOWN', 'REVIEW', 'HIGH_CONCERN'] = 'UNKNOWN'
    reviewed_by: str = Field(default='', max_length=128)
    observed_at: int = Field(ge=0)
    expires_at: int = Field(ge=1)
    visibility: Literal['private'] = 'private'
    policy_activated: Literal[False] = False
    advisory_only: Literal[True] = True

    @model_validator(mode='after')
    def validate_scope_and_review(self):
        _scope(self.tenant_id, self.org_id)
        if self.expires_at <= self.observed_at:
            raise ValueError('invalid validity interval')
        if self.kind == 'department_policy' and (not self.dept_id or not self.policy_id):
            raise ValueError('department and policy ID required')
        if (self.approved or self.kind.startswith('approved_') or self.kind == 'reviewed_exception') and not self.reviewed_by.strip():
            raise ValueError('explicit human reviewer required')
        if self.kind == 'approved_version' and self.version in {'UNKNOWN', '*', ''}:
            raise ValueError('exact approved version required')
        if self.kind == 'approved_publisher' and not self.publisher_id:
            raise ValueError('publisher required')
        if self.kind == 'approved_source' and not self.source_reference:
            raise ValueError('source required')
        if detect_secrets(self.model_dump_json()):
            raise ValueError('credentials must not be stored in private knowledge')
        return self


class PrivateOrgKnowledgeManager:
    def __init__(self, path=':memory:', *, max_records_per_org=10000):
        if type(max_records_per_org) is not int or max_records_per_org < 1:
            raise ValueError('positive storage bound required')
        self.max_records = max_records_per_org
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.execute('PRAGMA journal_mode=WAL')
        self._db.executescript('''
            CREATE TABLE IF NOT EXISTS private_orgs(
                tenant TEXT NOT NULL,org TEXT NOT NULL,payload TEXT NOT NULL,
                PRIMARY KEY(tenant,org));
            CREATE TABLE IF NOT EXISTS private_entries(
                tenant TEXT NOT NULL,org TEXT NOT NULL,id TEXT NOT NULL,revision INTEGER NOT NULL,
                entity TEXT NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,revoked INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(tenant,org,id));
            CREATE INDEX IF NOT EXISTS private_entity ON private_entries(tenant,org,entity);
        ''')

    @contextmanager
    def _write(self):
        # Serialize revision/state checks across manager instances/processes too.
        with self._lock:
            self._db.execute('BEGIN IMMEDIATE')
            try:
                yield
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise

    def register_org(self, organization: OrganizationSpec):
        organization = OrganizationSpec.model_validate(organization)
        scope = _scope(organization.tenant_id, organization.org_id)
        with self._write():
            previous = self._db.execute('SELECT payload FROM private_orgs WHERE tenant=? AND org=?', scope).fetchone()
            if previous and json.loads(previous[0])['status'] == 'REVOKED' and organization.status != 'REVOKED':
                raise ValueError('revoked organization cannot reactivate')
            self._db.execute('INSERT OR REPLACE INTO private_orgs VALUES(?,?,?)', (*scope, organization.model_dump_json()))

    def _active_org(self, tenant_id, org_id):
        scope = _scope(tenant_id, org_id)
        row = self._db.execute('SELECT payload FROM private_orgs WHERE tenant=? AND org=?', scope).fetchone()
        if row is None or json.loads(row[0])['status'] != 'ACTIVE':
            raise ValueError('unknown or inactive organization')
        return scope

    def put(self, record: PrivateKnowledgeRecord):
        # Revalidate even model_copy/model_construct inputs from trusted callers.
        record = PrivateKnowledgeRecord.model_validate(record.model_dump() if isinstance(record, BaseModel) else record)
        with self._write():
            scope = self._active_org(record.tenant_id, record.org_id)
            row = self._db.execute('SELECT revision,payload,revoked FROM private_entries WHERE tenant=? AND org=? AND id=?',
                                   (*scope, record.record_id)).fetchone()
            payload = record.model_dump_json()
            if row:
                if row[2]:
                    raise ValueError('permanently revoked knowledge ID')
                if row[0] == record.revision and row[1] == payload:
                    return False
                if row[0] >= record.revision:
                    raise ValueError('revision rollback or conflicting replay')
            elif self._db.execute('SELECT count(*) FROM private_entries WHERE tenant=? AND org=?', scope).fetchone()[0] >= self.max_records:
                raise ValueError('private knowledge budget exceeded')
            self._db.execute('INSERT OR REPLACE INTO private_entries VALUES(?,?,?,?,?,?,?,0)',
                (*scope, record.record_id, record.revision, record.entity_id, record.kind, payload))
            return True

    def query(self, *, tenant_id, org_id, now, entity_id=None, kind=None, dept_id=None):
        with self._lock:
            scope = self._active_org(tenant_id, org_id)
            rows = self._db.execute('SELECT payload FROM private_entries WHERE tenant=? AND org=? AND revoked=0 ORDER BY id', scope)
            result = []
            for (payload,) in rows:
                record = PrivateKnowledgeRecord.model_validate_json(payload)
                if not record.observed_at <= now < record.expires_at:
                    continue
                if entity_id is not None and record.entity_id != entity_id or kind is not None and record.kind != kind:
                    continue
                # Department knowledge is never returned to an unscoped request.
                if record.dept_id and record.dept_id != dept_id:
                    continue
                result.append(record)
            return tuple(result)

    def revoke(self, record_id, *, tenant_id, org_id):
        with self._write():
            scope = self._active_org(tenant_id, org_id)
            return self._db.execute('UPDATE private_entries SET revoked=1 WHERE tenant=? AND org=? AND id=?', (*scope, record_id)).rowcount == 1

    def export_public(self):
        return ()

    def shared_index_records(self):
        return ()

    def close(self):
        self._db.close()
