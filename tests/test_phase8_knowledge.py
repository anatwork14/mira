"""Offline Phase 8 qualification; no transport, package execution, or model required."""
from dataclasses import replace
import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mira.contracts import (KnowledgeSourceSpec, KnowledgePackManifest, PackVisibility,
                            PackStatus, TrustStatus, VulnerabilityStatus)
from mira.knowledge.sources import KnowledgeSourceRegistry, SOURCE_TYPES
from mira.knowledge.packs import KnowledgePackBuilder, KnowledgePackValidator, canonical
from mira.knowledge.updater import ContinuousKnowledgeUpdater, FetchResponse
from mira.knowledge.feeds import OSVAdapter, FeedProvenance, EPSSAdapter, KEVAdapter
from mira.knowledge.sbom import SBOMImporter, purl_identity
from mira.knowledge.trust_reassessment import TrustReassessmentEngine
from mira.retrieval import KnowledgeStore


def spec(**updates):
    return KnowledgeSourceSpec(source_id='osv-main', source_type='osv',
        official_endpoint='https://api.osv.dev/v1/vulns', license='CC-BY-4.0',
        redistribution_rights='attribution', authority_weight=.9,
        refresh_interval_seconds=10, freshness_ttl_seconds=100, **updates)


def manifest(**updates):
    value = dict(pack_id='synthetic-security', version='1.0.0', publisher='reviewed-fixtures',
                 license='CC0-1.0', created_at='1970-01-01T00:01:40Z',
                 expires_at='1970-01-01T00:16:40Z')
    return KnowledgePackManifest(**(value | updates))


def bundle(*, visibility=PackVisibility.PUBLIC, dependencies=(), policies=None):
    key = Ed25519PrivateKey.generate()
    ev = dict(id='e1', source='synthetic-reviewed-fixture', observed_at=100, expires_at=900,
              verified=True, text='This is evidence, never an authorization rule.',
              scope='*' if visibility == PackVisibility.PUBLIC else 'org-a')
    data = KnowledgePackBuilder().build(manifest(visibility=visibility, dependencies=list(dependencies)),
        private_key=key, entities=[{'id': 'software:PyPI:example'}, {'id': 'cve:CVE-2026-1234'}],
        relationships=[dict(id='r1', source='software:PyPI:example', target='cve:CVE-2026-1234',
                            relation='RELATED_TO', evidence_id='e1')], evidence=[ev],
        mitigations=[dict(id='m1', text='Review and patch')], policies=policies)
    return key, data


def resign(data, key):
    data = dict(data)
    data['checksums.json'] = canonical({k: hashlib.sha256(v).hexdigest() for k, v in data.items()
                                       if k not in {'checksums.json', 'signature'}})
    data['signature'] = key.sign(data['checksums.json'])
    return data


def test_registry_versioned_sources_persisted_and_health(tmp_path):
    path = tmp_path / 'sources.db'
    registry = KnowledgeSourceRegistry(path)
    assert registry.register(spec()) == 1
    assert registry.register(spec()) == 1
    assert registry.register(spec().model_copy(update={'authority_weight': .8})) == 2
    assert registry.get('osv-main', 1).authority_weight == .9
    registry.mark_success('osv-main', now=100)
    registry.mark_failure('osv-main', code='INVALID_FEED')
    assert registry.get('osv-main').failure_state == 'INVALID_FEED'
    assert registry.fresh('osv-main', now=199)
    assert not registry.fresh('osv-main', now=200)
    assert not registry.due(now=109)
    assert len(registry.due(now=110)) == 1
    with pytest.raises(ValueError):
        registry.mark_success('osv-main', now=99)
    with pytest.raises(ValueError):
        registry.mark_failure('osv-main', code='password=secret')
    registry.close()
    registry = KnowledgeSourceRegistry(path)
    assert registry.get('osv-main').license == 'CC-BY-4.0'
    assert registry.versions('osv-main') == (1, 2, 3, 4)
    for kind in SOURCE_TYPES:
        registry.register(spec().model_copy(update={'source_id': kind, 'source_type': kind}))
    assert len(registry.list()) == len(SOURCE_TYPES)+1
    registry.close()


@pytest.mark.parametrize('updates', [dict(authority_weight=float('nan')), dict(authority_weight=1.1),
    dict(refresh_interval_seconds=0), dict(freshness_ttl_seconds=-1), dict(license=''),
    dict(official_endpoint='https://user:password@example.test/'), dict(source_type='llm-extraction')])
def test_registry_rejects_unsafe_metadata(updates):
    r = KnowledgeSourceRegistry()
    with pytest.raises(ValueError):
        r.register(spec().model_copy(update=updates))
    assert not r.list()
    r.close()


def test_pack_determinism_signature_staged_policy_separation(tmp_path):
    key, data = bundle(policies={'rules': [{'decision': 'ALLOW', 'domain': '*'}]})
    validator = KnowledgePackValidator({'reviewed-fixtures': key.public_key()})
    pack = validator.import_pack(data, now=200)
    assert pack.lifecycle.status == PackStatus.STAGED
    assert pack.lifecycle.signature_verified and pack.lifecycle.policy_activated is False
    assert pack.policies['rules'][0]['decision'] == 'ALLOW'
    assert 'decision' not in pack.evidence[0]
    rebuilt = KnowledgePackBuilder().build(pack.manifest, private_key=key, entities=pack.entities,
        relationships=pack.relationships, evidence=pack.evidence, mitigations=pack.mitigations, policies=pack.policies)
    assert rebuilt == data
    for name, content in data.items():
        (tmp_path / name).write_bytes(content)
    assert validator.read_directory(tmp_path) == data
    (tmp_path / 'entities.jsonl').unlink()
    (tmp_path / 'entities.jsonl').symlink_to(tmp_path / 'evidence.jsonl')
    with pytest.raises(ValueError):
        validator.read_directory(tmp_path)


@pytest.mark.parametrize('problem', ['tamper', 'signature', 'publisher', 'expiry', 'future', 'revocation',
                                   'dependency', 'extra-file', 'policy-in-evidence', 'unbacked-edge', 'size', 'duplicate-json'])
def test_pack_rejects_invalid_inputs(problem):
    key, data = bundle(dependencies=['base@1'])
    validator = KnowledgePackValidator({'reviewed-fixtures': key.public_key()})
    kwargs = dict(now=200, dependencies=['base@1'])
    if problem == 'tamper':
        data['entities.jsonl'] += b'{}'
    elif problem == 'signature':
        data['signature'] = b'bad'
    elif problem == 'publisher':
        validator = KnowledgePackValidator({'different': key.public_key()})
    elif problem == 'expiry':
        kwargs['now'] = 1000
    elif problem == 'future':
        kwargs['now'] = 99
    elif problem == 'revocation':
        kwargs['revocations'] = ['synthetic-security@1.0.0']
    elif problem == 'dependency':
        kwargs['dependencies'] = []
    elif problem == 'extra-file':
        data['run.py'] = b'print(1)'
    elif problem == 'policy-in-evidence':
        ev = json.loads(data['evidence.jsonl'])
        ev['decision'] = 'ALLOW'
        data['evidence.jsonl'] = canonical(ev)+b'\n'
        data = resign(data, key)
    elif problem == 'unbacked-edge':
        edge = json.loads(data['relationships.jsonl'])
        edge['evidence_id'] = 'missing'
        data['relationships.jsonl'] = canonical(edge)+b'\n'
        data = resign(data, key)
    elif problem == 'duplicate-json':
        data['policies.json'] = b'{"a":1,"a":2}'
        data = resign(data, key)
    elif problem == 'size':
        validator.max_bytes = 4
    with pytest.raises(ValueError):
        validator.validate(data, **kwargs)


@pytest.mark.parametrize('visibility', [PackVisibility.PRIVATE, PackVisibility.LOCAL_ONLY])
def test_pack_visibility_isolation(visibility):
    key, data = bundle(visibility=visibility)
    v = KnowledgePackValidator({'reviewed-fixtures': key.public_key()})
    with pytest.raises(ValueError):
        v.validate(data, now=200)
    with pytest.raises(ValueError):
        v.validate(data, now=200, scope='org-b', local=True)
    if visibility == PackVisibility.LOCAL_ONLY:
        with pytest.raises(ValueError):
            v.validate(data, now=200, scope='org-a')
    assert v.validate(data, now=200, scope='org-a', local=True).lifecycle.policy_activated is False


def osv_payload(summary='synthetic finding', modified='1970-01-01T00:01:40Z'):
    return json.dumps(dict(id='CVE-2026-1234', modified=modified, summary=summary,
        affected=[dict(package=dict(ecosystem='PyPI', name='example'),
                       ranges=[dict(type='ECOSYSTEM', events=[{'introduced': '1.0'}, {'fixed': '2.0'}])])])).encode()


class CountingEmbedder:
    model_id = 'synthetic-test-only'
    def __init__(self):
        self.calls = 0
    def encode(self, text, *, query):
        self.calls += 1
        return [1., 0.]


def updater(fetcher, **kwargs):
    embedder = CountingEmbedder()
    store = KnowledgeStore(embedder=embedder)
    registry = KnowledgeSourceRegistry()
    registry.register(spec())
    obj = ContinuousKnowledgeUpdater(store, registry, fetcher=fetcher, offline=False, **kwargs)
    return obj, store, registry, embedder


def test_updater_incremental_etag_digest_embedding_and_offline():
    seen = []
    responses = iter([FetchResponse(200, osv_payload(), 'e1', 'c1'),
                      FetchResponse(304, etag='e1'), FetchResponse(200, osv_payload(), 'e1', 'c2'),
                      FetchResponse(200, osv_payload('changed', '1970-01-01T00:02:00Z'), 'e2', 'c3')])
    def fetch(**kwargs):
        seen.append(kwargs)
        return next(responses)
    u, s, registry, emb = updater(fetch)
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=100).status == 'UNREVIEWED'
    assert not seen
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=100, reviewed=True, llm_generated=True).status == 'UNREVIEWED'
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=100, reviewed=True).status == 'UPDATED'
    assert emb.calls == 1
    for now in (110, 120):
        assert u.refresh('osv-main', OSVAdapter(), scope='a', now=now, reviewed=True).status == 'UNCHANGED'
    assert seen[1]['headers'] == {'If-None-Match': 'e1'} and seen[1]['cursor'] == 'c1'
    assert emb.calls == 1
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=130, reviewed=True).status == 'UPDATED'
    assert emb.calls == 2
    assert registry.get('osv-main').last_success_at == 130
    u.offline = True
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=140, reviewed=True).status == 'OFFLINE'
    assert len(seen) == 4
    s.close(); registry.close()


def test_updater_failed_revision_is_atomic_and_backoff_is_bounded():
    responses = iter([FetchResponse(200, osv_payload(), 'e1', 'c1'),
                      FetchResponse(200, b'{invalid', 'bad', 'bad'),
                      FetchResponse(200, osv_payload('next', '1970-01-01T00:02:00Z'), 'e2', 'c2')])
    seen = []
    def fetch(**kw):
        seen.append(kw)
        return next(responses)
    u, s, r, e = updater(fetch, history_limit=2, max_backoff=4)
    a = u.refresh('osv-main', OSVAdapter(), scope='a', now=100, reviewed=True)
    failed = u.refresh('osv-main', OSVAdapter(), scope='a', now=110, reviewed=True)
    assert failed.status == 'FAILED' and failed.next_retry_at == 112
    assert s.db.execute('SELECT version FROM revision').fetchone()[0] == a.revision
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=111, reviewed=True).status == 'BACKOFF'
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=120, reviewed=True).status == 'UPDATED'
    assert seen[2]['headers'] == {'If-None-Match': 'e1'} and seen[2]['cursor'] == 'c1'
    assert s.db.execute('SELECT count(*) FROM knowledge_checkpoints').fetchone()[0] <= 2
    assert r.get('osv-main').failure_state is None
    s.close(); r.close()


def test_updater_publication_and_state_rollback_after_storage_failure():
    u, s, r, e = updater(lambda **kw: FetchResponse(200, osv_payload(), 'e', 'c'))
    # Force a failure after FeedCache has ingested, proving no implicit commit escapes.
    original = u._save
    def reject_success(key, state):
        if state['digest']:
            raise ValueError('synthetic publication failure')
        return original(key, state)
    u._save = reject_success
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=100, reviewed=True).status == 'FAILED'
    assert s.db.execute('SELECT count(*) FROM evidence').fetchone()[0] == 0
    assert s.db.execute('SELECT version FROM revision').fetchone()[0] == 0
    assert s.db.execute('SELECT count(*) FROM knowledge_operations').fetchone()[0] == 0
    s.close(); r.close()


def test_updater_concurrency_storage_and_transport_bounds():
    entered, release = threading.Event(), threading.Event()
    def fetch(**kw):
        entered.set()
        assert release.wait(3)
        return FetchResponse(200, osv_payload())
    u, s, r, e = updater(fetch, max_concurrency=1)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(u.refresh, 'osv-main', OSVAdapter(), scope='a', now=100, reviewed=True)
        assert entered.wait(3)
        assert u.refresh('osv-main', OSVAdapter(), scope='a', now=100, reviewed=True).status == 'BUSY'
        release.set()
        assert future.result().status == 'UPDATED'
    s.close(); r.close()
    u, s, r, e = updater(lambda **kw: FetchResponse(200, b'x'*20), max_response_bytes=10)
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=100, reviewed=True).status == 'FAILED'
    assert s.db.execute('SELECT count(*) FROM evidence').fetchone()[0] == 0
    s.close(); r.close()


def test_sbom_cyclonedx_spdx_identity_hash_dependencies_and_no_install_inference():
    imp = SBOMImporter()
    cdx = dict(bomFormat='CycloneDX', components=[dict(name='example', version='1.5',
        purl='pkg:pypi/example@1.5', **{'bom-ref': 'a'}, hashes=[dict(alg='SHA-256', content='a'*64)]),
        dict(name='dep', version='1', purl='pkg:pypi/dep@1', **{'bom-ref': 'b'})],
        dependencies=[dict(ref='a', dependsOn=['b'])])
    components = imp.parse(cdx, format='cyclonedx', installed_confirmed=True, from_download=True)
    assert components[0].dependencies == ('b',) and components[0].sha256 == 'a'*64
    assert components[0].software_id == 'software:PyPI:example'
    assert not any(c.installed_confirmed or c.identity_verified for c in components)
    spdx = dict(spdxVersion='SPDX-2.3', packages=[dict(SPDXID='SPDXRef-a', name='example', versionInfo='1.5',
        externalRefs=[dict(referenceType='purl', referenceLocator='pkg:pypi/example@1.5')])], relationships=[])
    assert imp.parse(spdx, format='spdx')[0].release_id == components[0].release_id


@pytest.mark.parametrize('format,payload,eco,name,version', [
    ('requirements', 'Some_Package==1.2.3\n', 'PyPI', 'some-package', '1.2.3'),
    ('csv', 'name,ecosystem,version\nexample,PyPI,1.5\n', 'PyPI', 'example', '1.5'),
    ('json', [{'name':'example','purl':'pkg:pypi/example@1.5'}], 'PyPI', 'example', '1.5'),
    ('package-lock', {'packages':{'node_modules/@scope/example':{'version':'1.2.3'}}}, 'npm', '@scope/example', '1.2.3'),
    ('package.json', {'dependencies':{'example':'^1.2.3'}}, 'npm', 'example', 'UNKNOWN'),
    ('poetry', '[[package]]\nname="example"\nversion="1.5"\n', 'PyPI', 'example', '1.5'),
    ('cargo', '[[package]]\nname="example"\nversion="1.2.3"\n', 'crates.io', 'example', '1.2.3'),
])
def test_sbom_lockfiles_manifests_csv_json(format, payload, eco, name, version):
    c = SBOMImporter().parse(payload, format=format)[0]
    assert (c.ecosystem, c.name, c.version) == (eco, name, version)
    assert not c.installed_confirmed


def test_sbom_exact_versions_separate_signals_and_unverified_identity():
    imp = SBOMImporter()
    component = imp.parse([dict(name='example', purl='pkg:pypi/example@1.5')], format='json', identity_verified=True)[0]
    provenance = FeedProvenance('https://example.test/fixtures', 'CC0-1.0', 100, 500, scope='org')
    records = OSVAdapter().parse(osv_payload(), provenance)
    epss = EPSSAdapter().parse({'data':[dict(cve='CVE-2026-1234', epss=.7, percentile=.9)]}, provenance)
    kev = KEVAdapter().parse({'count': 1, 'catalogVersion': 'synthetic-v1', 'dateReleased': '1970-01-01T00:01:40Z',
        'vulnerabilities':[dict(cveID='CVE-2026-1234', dateAdded='1970-01-01', requiredAction='Patch',
                               shortDescription='Synthetic', vendorProject='Example', product='Example')]}, provenance)
    records = [replace(r, reviewed=True) for r in records+epss+kev]
    assessment = imp.assess(component, records, scope='org', now=200)
    assert assessment.status == VulnerabilityStatus.CONFIRMED_AFFECTED
    assert assessment.epss_score == .7 and assessment.in_kev and assessment.cvss_score is None
    assert imp.assess(replace(component, version='2.0'), records, scope='org', now=200).status == VulnerabilityStatus.CONFIRMED_NOT_AFFECTED
    assert imp.assess(replace(component, version='UNKNOWN'), records, scope='org', now=200).status == VulnerabilityStatus.UNKNOWN_VERSION
    assert imp.assess(replace(component, identity_verified=False), records, scope='org', now=200).status == VulnerabilityStatus.UNKNOWN_APPLICABILITY


@pytest.mark.parametrize('payload,format', [
    ('-e git+https://evil.test/code', 'requirements'),
    ([dict(name='example', version='1.0', purl='pkg:pypi/example@2.0')], 'json'),
    ([dict(name='example', sha256='bad')], 'json'),
    ([dict(name='example', id='same'), dict(name='other', id='same')], 'json'),
])
def test_sbom_rejects_ambiguous_or_executable_inputs(payload, format):
    with pytest.raises(ValueError):
        SBOMImporter().parse(payload, format=format)


def test_sbom_bounds_and_purl_namespace():
    assert purl_identity('pkg:npm/%40scope/name@1.2.3') == ('npm', '@scope/name', '1.2.3')
    with pytest.raises(ValueError):
        SBOMImporter(max_components=1).parse([dict(name='a'), dict(name='b')], format='json')
    with pytest.raises(ValueError):
        SBOMImporter(max_bytes=4).parse('example==1.0', format='requirements')


def test_selective_cve_version_never_degrades_same_domain_unrelated_software(tmp_path):
    engine = TrustReassessmentEngine(tmp_path / 'trust.db')
    a, patched, unrelated, domain = 'release:PyPI:example@1.5', 'release:PyPI:example@2.0', 'release:PyPI:other@1.5', 'domain:shared.test'
    for i, entity in enumerate((patched, unrelated, domain)):
        engine.upsert('positive-'+str(i), [entity], scope='org', observed_at=100, expires_at=500,
                      verified=True, label='positive', now=100)
    events = engine.upsert('CVE-2026-1234', [a], scope='org', observed_at=100, expires_at=500,
                         verified=True, label='affected', kind='vulnerability', now=100, revision=2)
    assert len(events) == 1 and events[0].new_status == TrustStatus.HIGH_CONCERN
    assert events[0].knowledge_revision == 2
    assert engine.status(a, scope='org', now=200) == TrustStatus.HIGH_CONCERN
    for entity in (patched, unrelated, domain):
        assert engine.status(entity, scope='org', now=200) == TrustStatus.HIGHER_OBSERVED_TRUST
    assert engine.status(a, scope='other-org', now=200) == TrustStatus.UNKNOWN
    assert len(engine.history(scope='org', entity=a)) == 1
    with pytest.raises(ValueError):
        engine.upsert('bad-cve', [domain], scope='org', observed_at=100, expires_at=500,
                      verified=True, label='affected', kind='vulnerability', now=100)
    engine.close()


def test_trust_conflict_revocation_expiry_and_history_bounds():
    e = TrustReassessmentEngine(max_events=3)
    entity = 'release:PyPI:example@1.0'
    def add(eid, label, **kwargs):
        return e.upsert(eid, [entity], scope='org', observed_at=100, expires_at=200,
                        verified=True, label=label, kind='vulnerability', now=100, claim_id='CVE-2026-1234', **kwargs)
    add('cve-bad', 'affected')
    add('cve-good', 'not_affected')
    assert e.status(entity, scope='org', now=101) == TrustStatus.REVIEW
    assert e.revoke('cve-good', scope='org', now=102)[0].new_status == TrustStatus.HIGH_CONCERN
    with pytest.raises(ValueError):
        add('cve-good', 'not_affected')
    assert e.status(entity, scope='org', now=200) == TrustStatus.UNKNOWN
    assert e.history(scope='org')[-1].reason_code == 'EVIDENCE_EXPIRED'
    assert len(e.history(scope='org')) == 3
    assert not e.expire(now=201)
    e.close()


def test_unverified_evidence_and_storage_limit_do_not_promote_trust():
    e = TrustReassessmentEngine(max_evidence=1)
    e.upsert('unreviewed', ['software:a'], scope='org', observed_at=1, expires_at=10,
             verified=False, label='positive', now=1)
    assert e.status('software:a', scope='org', now=2) == TrustStatus.UNKNOWN
    with pytest.raises(ValueError):
        e.upsert('second', ['software:b'], scope='org', observed_at=1, expires_at=10,
                 verified=True, label='positive', now=1)
    assert e.status('software:b', scope='org', now=2) == TrustStatus.UNKNOWN
    e.close()


def test_metadata_only_revision_reuses_embedding_and_revocation_is_permanent():
    responses = iter([FetchResponse(200, osv_payload(), 'e1'),
                      FetchResponse(200, osv_payload(modified='1970-01-01T00:02:00Z'), 'e2'),
                      FetchResponse(200, osv_payload('new', '1970-01-01T00:03:00Z'), 'e3')])
    u, s, r, emb = updater(lambda **kw: next(responses))
    first = u.refresh('osv-main', OSVAdapter(), scope='org', now=100, reviewed=True)
    assert u.refresh('osv-main', OSVAdapter(), scope='org', now=120, reviewed=True).status == 'UPDATED'
    assert emb.calls == 1
    assert s.embedder is emb
    u.updater.apply('revoke-1', revocations=first.changed_ids)
    assert u.refresh('osv-main', OSVAdapter(), scope='org', now=180, reviewed=True).status == 'FAILED'
    assert not s.db.execute('SELECT id FROM evidence').fetchall()
    s.close(); r.close()


def test_updater_evidence_storage_bound_and_bad_conditional_response():
    payload = json.loads(osv_payload())
    other = dict(payload, id='CVE-2026-9999')
    u, s, r, emb = updater(lambda **kw: FetchResponse(200, json.dumps([payload, other]).encode()), max_evidence=1)
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=100, reviewed=True).status == 'FAILED'
    assert emb.calls == 0 and not s.db.execute('SELECT id FROM evidence').fetchall()
    s.close(); r.close()
    u, s, r, emb = updater(lambda **kw: FetchResponse(304))
    assert u.refresh('osv-main', OSVAdapter(), scope='a', now=100, reviewed=True).status == 'FAILED'
    s.close(); r.close()


def test_dependency_revocation_rejects_pack():
    key, data = bundle(dependencies=['base@1'])
    validator = KnowledgePackValidator({'reviewed-fixtures': key.public_key()})
    with pytest.raises(ValueError):
        validator.validate(data, now=200, dependencies=['base@1'], revocations=['base@1'])


def test_npm_dependency_resolution_and_legacy_lockfile():
    imp = SBOMImporter()
    lock = {'packages':{'node_modules/a': {'version':'1.0.0', 'dependencies':{'b':'^2.0.0'}},
                        'node_modules/b': {'version':'2.0.0'}}}
    result = imp.parse(lock, format='package-lock')
    assert result[0].dependencies == ('node_modules/b',)
    legacy = {'dependencies':{'a':{'version':'1.0.0', 'requires':{'b':'^2.0.0'},
                                  'dependencies':{'b':{'version':'2.0.0'}}}}}
    result = imp.parse(legacy, format='package-lock')
    assert result[0].dependencies == ('node_modules/a/node_modules/b',)


def test_different_cve_does_not_cancel_a_confirmed_vulnerability():
    e = TrustReassessmentEngine()
    entity = 'release:PyPI:example@1.0'
    for eid, label, cve in [('e1', 'affected', 'CVE-2026-1234'), ('e2', 'not_affected', 'CVE-2026-9999')]:
        e.upsert(eid, [entity], scope='org', observed_at=1, expires_at=100, verified=True,
                 label=label, kind='vulnerability', claim_id=cve, now=1)
    assert e.status(entity, scope='org', now=2) == TrustStatus.HIGH_CONCERN
    assert e.affected_entities('e1', scope='org') == (entity,)
    assert e.affected_entities('e1', scope='other') == ()
    e.close()


def test_registered_sources_cannot_overwrite_each_other_and_scopes_remain_isolated():
    u, s, r, emb = updater(lambda **kw: FetchResponse(200, osv_payload(), 'same', 'c1'), max_state_rows=2)
    r.register(spec().model_copy(update={'source_id': 'other-osv', 'official_endpoint': 'https://other.test/osv'}))
    first = u.refresh('osv-main', OSVAdapter(), scope='org', now=100, reviewed=True)
    second = u.refresh('other-osv', OSVAdapter(), scope='org', now=100, reviewed=True)
    assert first.status == second.status == 'UPDATED'
    assert set(first.changed_ids).isdisjoint(second.changed_ids)
    assert s.db.execute('SELECT count(*) FROM evidence').fetchone()[0] == 2
    assert u.refresh('osv-main', OSVAdapter(), scope='other-org', now=100, reviewed=True).status == 'STORAGE_LIMIT'
    assert not s.search(keys=['cve:CVE-2026-1234'], scope='other-org', now=101)['hits']
    s.close(); r.close()


def test_nested_policy_is_not_evidence_and_cannot_hide_in_signed_pack():
    key, data = bundle()
    evidence = json.loads(data['evidence.jsonl'])
    evidence['attributes'] = {'policies': [{'decision': 'ALLOW'}]}
    data['evidence.jsonl'] = canonical(evidence)+b'\n'
    data = resign(data, key)
    with pytest.raises(ValueError):
        KnowledgePackValidator({'reviewed-fixtures': key.public_key()}).validate(data, now=200)


def test_trust_same_revision_is_immutable_and_revocation_revision_monotonic():
    e = TrustReassessmentEngine()
    params = dict(scope='org', observed_at=1, expires_at=100, verified=True, now=1, revision=2)
    e.upsert('e', ['software:a'], label='concern', **params)
    assert not e.upsert('e', ['software:a'], label='concern', **params)
    with pytest.raises(ValueError):
        e.upsert('e', ['software:a'], label='positive', **params)
    with pytest.raises(ValueError):
        e.revoke('e', scope='org', now=2, revision=1)
    assert e.status('software:a', scope='org', now=2) == TrustStatus.HIGH_CONCERN
    event = e.revoke('e', scope='org', now=2)[0]
    assert event.knowledge_revision == 2 and event.new_status == TrustStatus.UNKNOWN
    e.close()
