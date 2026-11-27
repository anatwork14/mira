"""Private metadata graph and selective version-aware exposure reassessment.

Canonical software/publisher/source IDs never bridge organizations. Only explicit
dependency edges propagate candidate applicability. Hosting or a shared publisher
cannot propagate vulnerability, installation, authorization or compromise.
"""
from contextlib import contextmanager
from enum import Enum
import sqlite3
import threading
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mira.contracts import ManagedEndpoint, EnrollmentStatus
from mira.enterprise.private_kb import _scope
from mira.knowledge.vulnerability import osv_applicability, package_matches
from mira.policy.engine import detect_secrets


class ExposureState(str, Enum):
    CONFIRMED_AFFECTED_INSTALLATION = 'CONFIRMED_AFFECTED_INSTALLATION'
    POTENTIALLY_AFFECTED = 'POTENTIALLY_AFFECTED'
    HISTORICAL_DOWNLOAD = 'HISTORICAL_DOWNLOAD'
    NETWORK_EXPOSURE = 'NETWORK_EXPOSURE'
    UNKNOWN = 'UNKNOWN'
    CONFIRMED_NOT_AFFECTED = 'CONFIRMED_NOT_AFFECTED'
    CONFIRMED_COMPROMISE = 'CONFIRMED_COMPROMISE'


class _Metadata(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, strict=True)
    tenant_id: str
    org_id: str
    observed_at: int = Field(ge=0)
    expires_at: int = Field(ge=1)

    @model_validator(mode='after')
    def validate_metadata(self):
        _scope(self.tenant_id, self.org_id)
        if not self.observed_at < self.expires_at or len(self.model_dump_json()) > 32000:
            raise ValueError('bounded metadata and validity required')
        if detect_secrets(self.model_dump_json()):
            raise ValueError('secret material must not be persisted')
        return self


class AssetObservation(_Metadata):
    asset_id: str = Field(min_length=1, max_length=128)
    device_id: str = Field(min_length=1, max_length=128)
    software_id: str = Field(pattern=r'^software:.+', max_length=512)
    version: str = Field(default='UNKNOWN', max_length=128)
    ecosystem: str = Field(default='', max_length=128)
    package_name: str = Field(default='', max_length=256)
    identity_verified: bool = False
    state: Literal['installed', 'downloaded', 'network', 'declaration'] = 'declaration'
    evidence_id: str = Field(min_length=1, max_length=256)
    dependency_ids: tuple[str, ...] = Field(default=(), max_length=64)
    publisher_id: str = Field(default='', max_length=256)
    source_id: str = Field(default='', max_length=1024)
    policy_ids: tuple[str, ...] = Field(default=(), max_length=64)
    mitigation_ids: tuple[str, ...] = Field(default=(), max_length=64)
    criticality: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    revision: int = Field(default=1, ge=1)


class VulnerabilityEvidence(_Metadata):
    evidence_id: str = Field(min_length=1, max_length=256)
    cve_id: str = Field(pattern=r'^CVE-\d{4}-\d{4,}$')
    software_id: str = Field(pattern=r'^software:.+', max_length=512)
    ecosystem: str = Field(min_length=1, max_length=128)
    package_name: str = Field(min_length=1, max_length=256)
    affected: dict
    reviewed: bool = False
    source_reference: str = Field(min_length=1, max_length=1024)
    revision: int = Field(default=1, ge=1)
    cvss: float | None = Field(default=None, ge=0, le=10, allow_inf_nan=False)
    epss: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)
    in_kev: bool = False
    mitigation_ids: tuple[str, ...] = Field(default=(), max_length=64)

    @model_validator(mode='after')
    def validate_package(self):
        package = self.affected.get('package', {})
        if not isinstance(package, dict) or not package_matches(package, self.ecosystem, self.package_name):
            raise ValueError('OSV package identity must match declared binding')
        ranges, versions = self.affected.get('ranges', []), self.affected.get('versions', [])
        if not isinstance(versions, list) or any(not isinstance(v, str) for v in versions):
            raise ValueError('OSV explicit versions must be strings')
        if not isinstance(ranges, list) or len(ranges) > 64:
            raise ValueError('bounded OSV ranges required')
        for interval in ranges:
            if not isinstance(interval, dict) or not isinstance(interval.get('type'), str):
                raise ValueError('structured OSV range required')
            events = interval.get('events', [])
            if not isinstance(events, list) or len(events) > 128 or any(
                not isinstance(e, dict) or len(e) != 1 or any(not isinstance(k, str) or not isinstance(v, str) for k, v in e.items())
                for e in events):
                raise ValueError('bounded structured OSV events required')
        return self


class CompromiseEvidence(_Metadata):
    evidence_id: str = Field(min_length=1, max_length=256)
    asset_id: str = Field(min_length=1, max_length=128)
    verified: bool = False
    source_reference: str = Field(min_length=1, max_length=1024)
    revision: int = Field(default=1, ge=1)


class ExposureAssessment(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    tenant_id: str
    org_id: str
    device_id: str
    dept_id: str
    asset_id: str
    software_id: str
    version: str
    state: ExposureState
    installed_confirmed: bool
    cve_ids: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    mitigation_ids: tuple[str, ...] = ()
    cvss: float | None = None
    epss: float | None = None
    in_kev: bool = False
    asset_criticality: float | None = None
    priority_score: float = 0
    reason_codes: tuple[str, ...] = ()
    advisory_only: Literal[True] = True


class EnterpriseExposureGraph:
    """Incremental SQLite graph. The authenticated caller supplies scope.

    Priority weights are public heuristics, not exploit probabilities. Missing
    criticality contributes zero adjustment and remains None in the result.
    All reads reevaluate freshness; cached results never bypass expiration.
    """
    PRIORITY_BASE = {ExposureState.CONFIRMED_COMPROMISE: 80,
        ExposureState.CONFIRMED_AFFECTED_INSTALLATION: 50, ExposureState.POTENTIALLY_AFFECTED: 25,
        ExposureState.HISTORICAL_DOWNLOAD: 10, ExposureState.NETWORK_EXPOSURE: 10,
        ExposureState.UNKNOWN: 0, ExposureState.CONFIRMED_NOT_AFFECTED: 0}

    def __init__(self, path=':memory:', *, max_records_per_org=20000, max_dependency_nodes=256):
        if (type(max_records_per_org) is not int or max_records_per_org < 1 or
            type(max_dependency_nodes) is not int or not 1 <= max_dependency_nodes <= 4096):
            raise ValueError('positive graph bound required')
        self.max_records = max_records_per_org
        self.max_dependency_nodes = max_dependency_nodes
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute('PRAGMA journal_mode=WAL')
        self._db.executescript('''
            CREATE TABLE IF NOT EXISTS exposure_records(
                tenant TEXT NOT NULL,org TEXT NOT NULL,kind TEXT NOT NULL,id TEXT NOT NULL,
                subject TEXT NOT NULL,revision INTEGER NOT NULL,payload TEXT NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(tenant,org,kind,id));
            CREATE INDEX IF NOT EXISTS exposure_subject ON exposure_records(tenant,org,kind,subject);
            CREATE TABLE IF NOT EXISTS exposure_dependencies(
                tenant TEXT NOT NULL,org TEXT NOT NULL,asset TEXT NOT NULL,dependency TEXT NOT NULL,
                PRIMARY KEY(tenant,org,asset,dependency));
            CREATE INDEX IF NOT EXISTS exposure_reverse ON exposure_dependencies(tenant,org,dependency,asset);
        ''')

    @contextmanager
    def _write(self):
        with self._lock:
            self._db.execute('BEGIN IMMEDIATE')
            try:
                yield
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise

    def _put(self, kind, record_id, subject, record, revision):
        scope = _scope(record.tenant_id, record.org_id)
        payload = record.model_dump_json()
        row = self._db.execute('SELECT * FROM exposure_records WHERE tenant=? AND org=? AND kind=? AND id=?',
                               (*scope, kind, record_id)).fetchone()
        if row:
            if row['revoked']:
                raise ValueError('permanently revoked record')
            if row['revision'] == revision and row['payload'] == payload:
                return False
            if row['revision'] >= revision:
                raise ValueError('revision rollback or conflicting replay')
        elif self._db.execute('SELECT count(*) FROM exposure_records WHERE tenant=? AND org=?', scope).fetchone()[0] >= self.max_records:
            raise ValueError('exposure graph budget exceeded')
        self._db.execute('INSERT OR REPLACE INTO exposure_records VALUES(?,?,?,?,?,?,?,0)',
                         (*scope, kind, record_id, subject, revision, payload))
        return True

    def register_endpoint(self, endpoint: ManagedEndpoint):
        endpoint = ManagedEndpoint.model_validate(endpoint.model_dump() if isinstance(endpoint, BaseModel) else endpoint)
        _scope(endpoint.tenant_id, endpoint.org_id)
        if detect_secrets(endpoint.model_dump_json()):
            raise ValueError('endpoint credentials must not be persisted')
        with self._write():
            row = self._db.execute('SELECT * FROM exposure_records WHERE tenant=? AND org=? AND kind=? AND id=?',
                (endpoint.tenant_id, endpoint.org_id, 'endpoint', endpoint.device_id)).fetchone()
            if row and ManagedEndpoint.model_validate_json(row['payload']).enrollment_status == EnrollmentStatus.REVOKED and endpoint.enrollment_status != EnrollmentStatus.REVOKED:
                raise ValueError('revoked endpoint cannot reactivate')
            revision = row['revision']+1 if row else 1
            self._put('endpoint', endpoint.device_id, endpoint.dept_id, endpoint, revision)

    def upsert_asset(self, asset: AssetObservation):
        asset = AssetObservation.model_validate(asset.model_dump() if isinstance(asset, BaseModel) else asset)
        with self._write():
            endpoint = self._endpoint(asset.tenant_id, asset.org_id, asset.device_id)
            if endpoint is None:
                raise ValueError('asset requires a scoped enrolled endpoint')
            changed = self._put('asset', asset.asset_id, asset.software_id, asset, asset.revision)
            if changed:
                self._db.execute('DELETE FROM exposure_dependencies WHERE tenant=? AND org=? AND asset=?',
                                 (asset.tenant_id, asset.org_id, asset.asset_id))
                self._db.executemany('INSERT OR IGNORE INTO exposure_dependencies VALUES(?,?,?,?)',
                    [(asset.tenant_id, asset.org_id, asset.asset_id, d) for d in asset.dependency_ids])
            return changed

    def _endpoint(self, tenant, org, device):
        row = self._db.execute('SELECT payload FROM exposure_records WHERE tenant=? AND org=? AND kind=? AND id=? AND revoked=0',
                               (tenant, org, 'endpoint', device)).fetchone()
        return ManagedEndpoint.model_validate_json(row[0]) if row else None

    def _records(self, tenant, org, kind, model):
        return {r['id']: model.model_validate_json(r['payload']) for r in self._db.execute(
            'SELECT * FROM exposure_records WHERE tenant=? AND org=? AND kind=? AND revoked=0', (tenant, org, kind))}

    def _affected_assets(self, tenant, org, software_ids):
        assets = {r[0] for sid in software_ids for r in self._db.execute(
            "SELECT id FROM exposure_records WHERE tenant=? AND org=? AND kind='asset' AND subject=? AND revoked=0", (tenant, org, sid))}
        pending = list(assets)
        while pending:
            child = pending.pop()
            for (parent,) in self._db.execute('SELECT asset FROM exposure_dependencies WHERE tenant=? AND org=? AND dependency=?', (tenant, org, child)):
                if parent not in assets:
                    assets.add(parent); pending.append(parent)
        return assets

    def apply_vulnerability(self, evidence: VulnerabilityEvidence, *, now):
        evidence = VulnerabilityEvidence.model_validate(evidence.model_dump() if isinstance(evidence, BaseModel) else evidence)
        with self._write():
            old = self._db.execute("SELECT subject FROM exposure_records WHERE tenant=? AND org=? AND kind='vulnerability' AND id=?",
                                  (evidence.tenant_id, evidence.org_id, evidence.evidence_id)).fetchone()
            self._put('vulnerability', evidence.evidence_id, evidence.software_id, evidence, evidence.revision)
            ids = self._affected_assets(evidence.tenant_id, evidence.org_id,
                {evidence.software_id} | ({old[0]} if old else set()))
            return self.assess(tenant_id=evidence.tenant_id, org_id=evidence.org_id, now=now, asset_ids=ids)

    def record_compromise(self, evidence: CompromiseEvidence, *, now):
        evidence = CompromiseEvidence.model_validate(evidence.model_dump() if isinstance(evidence, BaseModel) else evidence)
        with self._write():
            self._put('compromise', evidence.evidence_id, evidence.asset_id, evidence, evidence.revision)
            return self.assess(tenant_id=evidence.tenant_id, org_id=evidence.org_id, now=now, asset_ids={evidence.asset_id})

    def revoke(self, evidence_id, *, tenant_id, org_id, now, kind='vulnerability'):
        _scope(tenant_id, org_id)
        if kind not in {'vulnerability', 'compromise'}:
            raise ValueError('only intelligence revocation supported here')
        with self._write():
            row = self._db.execute('SELECT subject FROM exposure_records WHERE tenant=? AND org=? AND kind=? AND id=?',
                                  (tenant_id, org_id, kind, evidence_id)).fetchone()
            if not row:
                return ()
            self._db.execute('UPDATE exposure_records SET revoked=1 WHERE tenant=? AND org=? AND kind=? AND id=?',
                             (tenant_id, org_id, kind, evidence_id))
            ids = self._affected_assets(tenant_id, org_id, {row[0]}) if kind == 'vulnerability' else {row[0]}
            return self.assess(tenant_id=tenant_id, org_id=org_id, now=now, asset_ids=ids)

    def assess(self, *, tenant_id, org_id, now, asset_ids=None):
        _scope(tenant_id, org_id)
        with self._lock:
            assets = self._records(tenant_id, org_id, 'asset', AssetObservation)
            vulnerabilities = self._records(tenant_id, org_id, 'vulnerability', VulnerabilityEvidence)
            compromise = self._records(tenant_id, org_id, 'compromise', CompromiseEvidence)
            by_software = {}
            for evidence in vulnerabilities.values():
                by_software.setdefault(evidence.software_id, []).append(evidence)
            results = []
            for asset in sorted(assets.values(), key=lambda a: a.asset_id):
                if asset_ids is not None and asset.asset_id not in asset_ids:
                    continue
                endpoint = self._endpoint(tenant_id, org_id, asset.device_id)
                installed = bool(asset.state == 'installed' and asset.observed_at <= now < asset.expires_at and
                                 endpoint and endpoint.enrollment_status == EnrollmentStatus.ACTIVE)
                # Cycles and other-device dependencies cannot expand identity.
                pending, seen, members, missing = [asset.asset_id], set(), [], False
                while pending:
                    aid = pending.pop()
                    if aid in seen:
                        continue
                    if len(seen) >= self.max_dependency_nodes:
                        missing = True; break
                    seen.add(aid)
                    member = assets.get(aid)
                    if member is None or member.device_id != asset.device_id or not member.observed_at <= now < member.expires_at:
                        missing = True; continue
                    members.append(member); pending.extend(member.dependency_ids)
                outcomes, relevant, claims = [], [], {}
                for member in members:
                    for ev in by_software.get(member.software_id, ()):
                        if ev.software_id != member.software_id or not ev.reviewed or not ev.observed_at <= now < ev.expires_at:
                            continue
                        matched = member.identity_verified and member.ecosystem == ev.ecosystem and member.package_name == ev.package_name
                        outcome = osv_applicability(ev.affected, member.version, member.ecosystem)[0] if matched else None
                        if member.version.upper() in {'UNKNOWN', '', '*', 'LATEST'}:
                            outcome = None
                        # A dependency declaration/download is never proof of installed vulnerable code.
                        confirmed_member = member.state == 'installed'
                        outcomes.append((outcome, confirmed_member)); relevant.append(ev)
                        claims.setdefault((member.asset_id, ev.cve_id), set()).add(outcome)
                live_compromise = [ev for ev in compromise.values() if ev.asset_id == asset.asset_id and
                    ev.verified and ev.observed_at <= now < ev.expires_at]
                codes = []
                conflict = any({True, False} <= states for states in claims.values())
                if live_compromise:
                    state = ExposureState.CONFIRMED_COMPROMISE
                elif not asset.observed_at <= now < asset.expires_at:
                    state = ExposureState.UNKNOWN; codes.append('STALE_ASSET')
                elif asset.state == 'downloaded':
                    state = ExposureState.HISTORICAL_DOWNLOAD
                elif asset.state == 'network':
                    state = ExposureState.NETWORK_EXPOSURE
                elif conflict:
                    state = ExposureState.POTENTIALLY_AFFECTED
                elif installed and any(value is True and present for value, present in outcomes):
                    state = ExposureState.CONFIRMED_AFFECTED_INSTALLATION
                elif any(value is True or value is None for value, _ in outcomes):
                    state = ExposureState.POTENTIALLY_AFFECTED
                elif installed and outcomes and not missing and all(value is False for value, _ in outcomes):
                    state = ExposureState.CONFIRMED_NOT_AFFECTED
                    codes.append('ONLY_ASSESSED_CVES_NOT_BROAD_SAFETY')
                else:
                    state = ExposureState.UNKNOWN
                if conflict:
                    codes.append('CONFLICTING_APPLICABILITY_REVIEW')
                if missing:
                    codes.append('DEPENDENCY_COVERAGE_INCOMPLETE')
                if asset.criticality is None:
                    codes.append('ASSET_CRITICALITY_UNKNOWN')
                cvss = max((ev.cvss for ev in relevant if ev.cvss is not None), default=None)
                epss = max((ev.epss for ev in relevant if ev.epss is not None), default=None)
                kev = any(ev.in_kev for ev in relevant)
                base = self.PRIORITY_BASE[state]
                priority = min(100., base + (10 if kev else 0) + (cvss or 0) + 10*(epss or 0) + 10*(asset.criticality or 0)) if base else 0.
                results.append(ExposureAssessment(tenant_id=tenant_id, org_id=org_id, device_id=asset.device_id,
                    dept_id=endpoint.dept_id if endpoint else '', asset_id=asset.asset_id, software_id=asset.software_id,
                    version=asset.version, state=state, installed_confirmed=installed,
                    cve_ids=tuple(sorted({ev.cve_id for ev in relevant})),
                    evidence_ids=tuple(sorted({ev.evidence_id for ev in [*relevant, *live_compromise]})),
                    mitigation_ids=tuple(sorted({mid for ev in relevant for mid in ev.mitigation_ids} | set(asset.mitigation_ids))),
                    cvss=cvss, epss=epss, in_kev=kev, asset_criticality=asset.criticality, priority_score=priority,
                    reason_codes=tuple(codes)))
            return tuple(sorted(results, key=lambda r: (-r.priority_score, r.asset_id)))

    def subgraph(self, *, tenant_id, org_id, device_id, now, max_nodes=64, max_edges=512):
        _scope(tenant_id, org_id)
        if (type(max_nodes) is not int or not 1 <= max_nodes <= 256 or
            type(max_edges) is not int or not 1 <= max_edges <= 2048):
            raise ValueError('bounded subgraph required')
        with self._lock:
            endpoint = self._endpoint(tenant_id, org_id, device_id)
            if endpoint is None:
                return dict(nodes=(), edges=(), truncated=False)
            nodes, edges, truncated = set(), [], False
            def edge(src, rel, dst, evidence_id):
                nonlocal truncated
                if len(nodes | {src, dst}) > max_nodes or len(edges) >= max_edges:
                    truncated = True; return
                nodes.update((src, dst)); edges.append((src, rel, dst, evidence_id))
            org_node = 'org:'+org_id
            device_node = 'device:'+device_id
            edge(org_node, 'HAS_DEPARTMENT', 'department:'+endpoint.dept_id, 'endpoint:'+device_id)
            edge('department:'+endpoint.dept_id, 'HAS_DEVICE', device_node, 'endpoint:'+device_id)
            assets = self._records(tenant_id, org_id, 'asset', AssetObservation)
            for a in sorted(assets.values(), key=lambda a: a.asset_id):
                if a.device_id != device_id or not a.observed_at <= now < a.expires_at:
                    continue
                aid = 'asset:'+a.asset_id
                edge(device_node, 'INSTALLED_SOFTWARE' if a.state == 'installed' and endpoint.enrollment_status == EnrollmentStatus.ACTIVE else 'OBSERVED_SOFTWARE', aid, a.evidence_id)
                edge(aid, 'VERSION_OF', a.software_id, a.evidence_id)
                edge(aid, 'HAS_VERSION', 'version:'+a.software_id+'@'+a.version, a.evidence_id)
                for dep in a.dependency_ids:
                    target = assets.get(dep)
                    if target and target.device_id == device_id and target.observed_at <= now < target.expires_at:
                        edge(aid, 'DEPENDS_ON', 'asset:'+dep, a.evidence_id)
                for target, rel in [(a.publisher_id, 'PUBLISHED_BY'), (a.source_id, 'SOURCE'),
                                    *[(v, 'GOVERNED_BY') for v in a.policy_ids], *[(v, 'MITIGATED_BY') for v in a.mitigation_ids]]:
                    if target:
                        edge(aid, rel, target, a.evidence_id)
            device_assets = {a.asset_id for a in assets.values() if a.device_id == device_id}
            for result in self.assess(tenant_id=tenant_id, org_id=org_id, now=now, asset_ids=device_assets):
                if result.device_id == device_id:
                    for cve in result.cve_ids:
                        edge('asset:'+result.asset_id, 'APPLICABILITY_REVIEW', 'cve:'+cve, ','.join(result.evidence_ids))
                    for mitigation in result.mitigation_ids:
                        edge('asset:'+result.asset_id, 'MITIGATED_BY', mitigation, ','.join(result.evidence_ids))
            return dict(nodes=tuple(sorted(nodes)), edges=tuple(edges), truncated=truncated)

    def export_public(self):
        return ()

    def close(self):
        self._db.close()
