"""Offline Phase 9 qualification. Encoder doubles are not live E5 benchmarks."""
import pytest

from mira.enterprise.catalog import ReviewedSoftwareCatalog
from mira.knowledge.bootstrap import SOFTWARE
from mira.contracts import OrganizationSpec
from mira.enterprise.private_kb import PrivateOrgKnowledgeManager, PrivateKnowledgeRecord
from mira.enterprise.exposure_graph import (EnterpriseExposureGraph, AssetObservation,
    VulnerabilityEvidence, CompromiseEvidence, ExposureState as State)
from mira.contracts import ManagedEndpoint, EnrollmentStatus


class Encoder:
    model_id = 'synthetic@1'
    def __init__(self):
        self.calls = []
    def encode(self, text, *, query):
        self.calls.append((text, query))
        return [1., 0.]


def test_catalog_coverage_exact_graph_guidance_separation():
    encoder = Encoder()
    catalog = ReviewedSoftwareCatalog(observed_at=100, expires_at=1000, embedder=encoder)
    report = catalog.coverage_report(now=200)
    assert len(report['by_category']) >= 10
    assert report['software'] >= 30 and report['publishers'] >= 15
    assert report['guidance_by_language']['en'] >= 8 and report['guidance_by_language']['vi'] >= 8
    assert report['embedded_guidance'] == len(encoder.calls) >= 16
    assert report['embedded_exact_facts'] == report['embedded_relationships'] == 0
    assert all(not query for _, query in encoder.calls)
    fact = catalog.exact('software:python', now=200)
    assert fact['listed'] and not fact['approved'] and fact['authorization'] == 'UNKNOWN'
    assert catalog.exact('software:python.evil', now=200) is None
    assert catalog.relationships('domain:python.org', now=200) == ()
    reviewed_urls = {r[4] for r in SOFTWARE}
    for fact in catalog.export_public(now=200):
        if fact['official_url']:
            assert fact['official_url'] in reviewed_urls
    assert catalog.exact('software:chatgpt', now=200)['official_url'] is None
    assert catalog.search_guidance('credential', now=200)
    assert any(g.language == 'vi' for g in catalog.search_guidance('xác minh', now=200))
    calls = len(encoder.calls)
    for key in ['domain:example.com', 'CVE-2026-12345', 'https://example.com', 'a'*64, 'example.com', 'software:python']:
        assert catalog.search_guidance(key, now=200, semantic=True) == ()
    assert len(encoder.calls) == calls
    catalog.search_guidance('review software download', now=200, semantic=True)
    assert encoder.calls[-1][1] is True
    fact['publisher_id'] = 'evil'
    assert catalog.exact('software:python', now=200)['publisher_id'] != 'evil'
    assert catalog.exact('software:python', now=1000) is None
    assert catalog.search_guidance('credential', now=1000) == ()
    assert catalog.export_public(now=99) == ()
    catalog.close()


def test_catalog_reproducibility_and_input_bounds():
    a = ReviewedSoftwareCatalog(observed_at=100, expires_at=1000)
    b = ReviewedSoftwareCatalog(observed_at=100, expires_at=1000)
    assert a.export_public(now=200) == b.export_public(now=200)
    assert a.coverage_report(now=1000)['freshness'] == 'expired'
    with pytest.raises(ValueError):
        a.search_guidance('x'*2049, now=200)
    with pytest.raises(ValueError):
        ReviewedSoftwareCatalog(observed_at=True, expires_at=1000)
    a.close(); b.close()


def org(tenant='tenant-a', organization='org-a', **kwargs):
    return OrganizationSpec(tenant_id=tenant, org_id=organization, display_name=organization, **kwargs)


def private_record(**kwargs):
    return PrivateKnowledgeRecord(**dict(dict(record_id='r', tenant_id='tenant-a', org_id='org-a',
        entity_id='software:python', kind='software_whitelist', listed=True, observed_at=100,
        expires_at=1000), **kwargs))


def test_private_shared_canonical_ids_never_cross_tenant_org_or_public(tmp_path):
    path = tmp_path/'private.db'
    manager = PrivateOrgKnowledgeManager(path)
    for tenant, organization in [('tenant-a', 'org-a'), ('tenant-b', 'org-a'), ('tenant-a', 'org-b')]:
        manager.register_org(org(tenant, organization))
        manager.put(private_record(tenant_id=tenant, org_id=organization, guidance=tenant+'/'+organization))
    assert manager.export_public() == manager.shared_index_records() == ()
    for tenant, organization in [('tenant-a', 'org-a'), ('tenant-b', 'org-a'), ('tenant-a', 'org-b')]:
        found = manager.query(tenant_id=tenant, org_id=organization, entity_id='software:python', now=200)
        assert len(found) == 1 and found[0].guidance == tenant+'/'+organization
        assert found[0].policy_activated is False and found[0].advisory_only is True
        assert found[0].approved is False and found[0].identity_verified is False
    assert manager.query(tenant_id='tenant-a', org_id='org-a', entity_id='software:python.evil', now=200) == ()
    with pytest.raises(ValueError):
        manager.query(tenant_id='*', org_id='org-a', now=200)
    with pytest.raises(ValueError):
        manager.query(tenant_id='tenant-x', org_id='org-a', now=200)
    manager.close()
    reopened = PrivateOrgKnowledgeManager(path)
    assert len(reopened.query(tenant_id='tenant-a', org_id='org-a', now=200)) == 1
    reopened.close()


def test_private_revision_expiry_revocation_and_department_isolation():
    manager = PrivateOrgKnowledgeManager(max_records_per_org=2); manager.register_org(org())
    record = private_record()
    assert manager.put(record) and not manager.put(record)
    with pytest.raises(ValueError):
        manager.put(private_record(guidance='conflicting replay'))
    assert manager.put(private_record(revision=2))
    with pytest.raises(ValueError):
        manager.put(record)
    policy = private_record(record_id='p', kind='department_policy', dept_id='finance', policy_id='p1', guidance='Hold external transfers')
    manager.put(policy)
    context = dict(tenant_id='tenant-a', org_id='org-a')
    assert len(manager.query(**context, now=200)) == 1
    assert len(manager.query(**context, now=200, dept_id='finance')) == 2
    assert len(manager.query(**context, now=200, dept_id='engineering')) == 1
    assert manager.query(**context, now=99) == manager.query(**context, now=1000) == ()
    with pytest.raises(ValueError):
        manager.put(private_record(record_id='overflow'))
    assert manager.revoke('r', **context)
    with pytest.raises(ValueError):
        manager.put(private_record(revision=3))
    manager.register_org(org(status='REVOKED'))
    with pytest.raises(ValueError):
        manager.query(**context, now=200)
    with pytest.raises(ValueError):
        manager.register_org(org())
    manager.close()


@pytest.mark.parametrize('changes', [dict(approved=True), dict(kind='reviewed_exception'),
    dict(kind='approved_version', reviewed_by='reviewer'), dict(kind='approved_publisher', reviewed_by='reviewer'),
    dict(kind='approved_source', reviewed_by='reviewer'), dict(kind='department_policy'),
    dict(visibility='public'), dict(policy_activated=True), dict(advisory_only=False),
    dict(guidance='AKIAIOSFODNN7EXAMPLE'), dict(expires_at=100), dict(revision=True)])
def test_private_rejects_unsafe_records(changes):
    with pytest.raises(ValueError):
        private_record(**changes)


@pytest.mark.parametrize('kind,fields', [
    ('approved_version', {'version': '3.12.1'}), ('approved_publisher', {'publisher_id': 'publisher:PSF'}),
    ('approved_source', {'source_reference': 'https://www.python.org/downloads/'}), ('reviewed_exception', {})])
def test_private_reviewed_metadata_still_never_authorizes(kind, fields):
    manager = PrivateOrgKnowledgeManager(); manager.register_org(org())
    manager.put(private_record(kind=kind, reviewed_by='security-reviewer', **fields))
    record = manager.query(tenant_id='tenant-a', org_id='org-a', now=200)[0]
    assert record.advisory_only and not record.policy_activated
    manager.close()


def endpoint(tenant='tenant-a', organization='org-a', device='device-a'):
    return ManagedEndpoint(tenant_id=tenant, org_id=organization, device_id=device,
                           dept_id='engineering', enrollment_status=EnrollmentStatus.ACTIVE)


def asset(**kwargs):
    return AssetObservation(**dict(dict(tenant_id='tenant-a', org_id='org-a', asset_id='a',
        device_id='device-a', software_id='software:demo', ecosystem='PyPI', package_name='demo',
        identity_verified=True, version='1.0', state='installed', evidence_id='inventory:a',
        observed_at=100, expires_at=1000), **kwargs))


def vulnerability(**kwargs):
    return VulnerabilityEvidence(**dict(dict(tenant_id='tenant-a', org_id='org-a', evidence_id='v1',
        cve_id='CVE-2026-12345', software_id='software:demo', ecosystem='PyPI', package_name='demo',
        affected={'package': {'ecosystem': 'PyPI', 'name': 'demo'}, 'ranges': [
            {'type': 'ECOSYSTEM', 'events': [{'introduced': '0'}, {'fixed': '2.0'}]}]},
        observed_at=100, expires_at=1000, reviewed=True, source_reference='fixture:reviewed-osv',
        cvss=8.5, epss=.4, in_kev=True, mitigation_ids=('mitigation:upgrade',)), **kwargs))


CONTEXT = dict(tenant_id='tenant-a', org_id='org-a')


def test_exposure_selective_version_matching_and_no_shared_source_trust():
    graph = EnterpriseExposureGraph(); graph.register_endpoint(endpoint())
    for a in [asset(source_id='url:https://shared.test'),
        asset(asset_id='fixed', version='2.0'), asset(asset_id='unknown', version='UNKNOWN'),
        asset(asset_id='unrelated', software_id='software:other', source_id='url:https://shared.test')]:
        graph.upsert_asset(a)
    results = {r.asset_id: r for r in graph.apply_vulnerability(vulnerability(), now=200)}
    assert set(results) == {'a', 'fixed', 'unknown'}
    assert results['a'].state == State.CONFIRMED_AFFECTED_INSTALLATION
    assert results['fixed'].state == State.CONFIRMED_NOT_AFFECTED
    assert results['unknown'].state == State.POTENTIALLY_AFFECTED
    assert results['a'].cvss == 8.5 and results['a'].epss == .4 and results['a'].in_kev
    assert results['a'].asset_criticality is None
    assert 'ASSET_CRITICALITY_UNKNOWN' in results['a'].reason_codes
    assert results['a'].priority_score == 72.5
    assert results['a'].state != State.CONFIRMED_COMPROMISE
    assert results['a'].mitigation_ids == ('mitigation:upgrade',)
    all_results = {r.asset_id: r for r in graph.assess(**CONTEXT, now=200)}
    assert all_results['unrelated'].state == State.UNKNOWN
    assert all_results['unrelated'].cve_ids == ()
    graph.close()


def test_exposure_download_network_unknown_and_expiry_are_distinct():
    graph = EnterpriseExposureGraph(); graph.register_endpoint(endpoint())
    for state in ['installed', 'downloaded', 'network', 'declaration']:
        graph.upsert_asset(asset(asset_id=state, state=state))
    graph.apply_vulnerability(vulnerability(), now=200)
    results = {r.asset_id: r for r in graph.assess(**CONTEXT, now=200)}
    assert results['installed'].state == State.CONFIRMED_AFFECTED_INSTALLATION
    assert results['downloaded'].state == State.HISTORICAL_DOWNLOAD
    assert results['network'].state == State.NETWORK_EXPOSURE
    assert results['declaration'].state == State.POTENTIALLY_AFFECTED
    assert all(not results[s].installed_confirmed for s in ['downloaded', 'network', 'declaration'])
    assert all(r.state == State.UNKNOWN for r in graph.assess(**CONTEXT, now=1000))
    assert all(r.state != State.CONFIRMED_COMPROMISE for r in results.values())
    graph.close()


def test_dependency_cycles_reverse_reassessment_and_other_device_isolation():
    graph = EnterpriseExposureGraph(); graph.register_endpoint(endpoint()); graph.register_endpoint(endpoint(device='device-b'))
    graph.upsert_asset(asset(asset_id='app', software_id='software:app', dependency_ids=('a',)))
    graph.upsert_asset(asset(dependency_ids=('app',)))
    graph.upsert_asset(asset(asset_id='other', device_id='device-b', software_id='software:other', dependency_ids=('a',)))
    results = {r.asset_id: r for r in graph.apply_vulnerability(vulnerability(), now=200)}
    assert results['app'].state == State.CONFIRMED_AFFECTED_INSTALLATION
    assert results['other'].state == State.UNKNOWN
    assert 'DEPENDENCY_COVERAGE_INCOMPLETE' in results['other'].reason_codes
    revoked = graph.revoke('v1', **CONTEXT, now=201)
    assert all(r.state == State.UNKNOWN for r in revoked)
    with pytest.raises(ValueError):
        graph.apply_vulnerability(vulnerability(revision=2), now=202)
    graph.close()


def test_enterprise_graph_tenant_isolation_subgraph_bounds_and_no_public_export(tmp_path):
    graph = EnterpriseExposureGraph(tmp_path/'exposure.db')
    graph.register_endpoint(endpoint()); graph.register_endpoint(endpoint(tenant='tenant-b'))
    graph.upsert_asset(asset(publisher_id='publisher:Demo', source_id='url:https://shared.test',
        policy_ids=('policy:eng',), mitigation_ids=('mitigation:review',)))
    graph.upsert_asset(asset(tenant_id='tenant-b'))
    graph.apply_vulnerability(vulnerability(), now=200)
    assert graph.assess(tenant_id='tenant-b', org_id='org-a', now=200)[0].state == State.UNKNOWN
    sub = graph.subgraph(**CONTEXT, device_id='device-a', now=200)
    relations = {edge[1] for edge in sub['edges']}
    assert {'HAS_DEPARTMENT', 'HAS_DEVICE', 'INSTALLED_SOFTWARE', 'VERSION_OF', 'HAS_VERSION',
            'PUBLISHED_BY', 'SOURCE', 'GOVERNED_BY', 'MITIGATED_BY', 'APPLICABILITY_REVIEW'} <= relations
    tiny = graph.subgraph(**CONTEXT, device_id='device-a', now=200, max_nodes=3)
    assert tiny['truncated'] and len(tiny['nodes']) <= 3
    assert all(src in tiny['nodes'] and dst in tiny['nodes'] for src, _, dst, _ in tiny['edges'])
    assert graph.subgraph(tenant_id='missing', org_id='org-a', device_id='device-a', now=200)['nodes'] == ()
    assert graph.export_public() == ()
    graph.close()
    reopened = EnterpriseExposureGraph(tmp_path/'exposure.db')
    assert reopened.assess(**CONTEXT, now=200)[0].state == State.CONFIRMED_AFFECTED_INSTALLATION
    reopened.close()


def test_compromise_requires_separate_verified_fresh_evidence():
    graph = EnterpriseExposureGraph(); graph.register_endpoint(endpoint()); graph.upsert_asset(asset())
    graph.apply_vulnerability(vulnerability(), now=200)
    fields = dict(**CONTEXT, asset_id='a', evidence_id='incident', observed_at=100,
                  expires_at=300, source_reference='fixture:incident-investigation')
    result = graph.record_compromise(CompromiseEvidence(**fields), now=200)[0]
    assert result.state != State.CONFIRMED_COMPROMISE
    result = graph.record_compromise(CompromiseEvidence(**fields, verified=True, revision=2), now=200)[0]
    assert result.state == State.CONFIRMED_COMPROMISE
    assert graph.assess(**CONTEXT, now=300)[0].state == State.CONFIRMED_AFFECTED_INSTALLATION
    graph.revoke('incident', **CONTEXT, now=201, kind='compromise')
    assert graph.assess(**CONTEXT, now=201)[0].state != State.CONFIRMED_COMPROMISE
    graph.close()


@pytest.mark.parametrize('changes', [dict(reviewed=False), dict(observed_at=250), dict(expires_at=150)])
def test_unreviewed_future_expired_intelligence_never_confirms(changes):
    graph = EnterpriseExposureGraph(); graph.register_endpoint(endpoint()); graph.upsert_asset(asset())
    assert graph.apply_vulnerability(vulnerability(**changes), now=200)[0].state == State.UNKNOWN
    graph.close()


@pytest.mark.parametrize('changes', [dict(version='UNKNOWN'), dict(ecosystem='Maven'),
    dict(identity_verified=False), dict(package_name='lookalike')])
def test_incomplete_identity_version_or_ecosystem_abstains(changes):
    graph = EnterpriseExposureGraph(); graph.register_endpoint(endpoint()); graph.upsert_asset(asset(**changes))
    assert graph.apply_vulnerability(vulnerability(), now=200)[0].state == State.POTENTIALLY_AFFECTED
    graph.close()


def test_exposure_revisions_metadata_only_and_storage_bounds():
    graph = EnterpriseExposureGraph(max_records_per_org=3); graph.register_endpoint(endpoint())
    graph.upsert_asset(asset()); graph.apply_vulnerability(vulnerability(), now=200)
    assert not graph.upsert_asset(asset())
    with pytest.raises(ValueError):
        graph.upsert_asset(asset(version='2.0'))
    assert graph.upsert_asset(asset(version='2.0', revision=2))
    with pytest.raises(ValueError):
        graph.upsert_asset(asset(asset_id='extra'))
    for changes in [dict(raw_payload='secret'), dict(evidence_id='AKIAIOSFODNN7EXAMPLE'), dict(criticality=float('nan'))]:
        with pytest.raises(ValueError):
            asset(**changes)
    with pytest.raises(ValueError):
        graph.upsert_asset(asset(device_id='unenrolled', revision=3))
    graph.close()


def test_conflicting_same_cve_holds_but_other_cves_do_not_create_conflict():
    graph = EnterpriseExposureGraph(); graph.register_endpoint(endpoint()); graph.upsert_asset(asset())
    graph.apply_vulnerability(vulnerability(), now=200)
    not_affected = {'package': {'ecosystem': 'PyPI', 'name': 'demo'}, 'ranges': [
        {'type': 'ECOSYSTEM', 'events': [{'introduced': '2.0'}, {'fixed': '3.0'}]}]}
    result = graph.apply_vulnerability(vulnerability(evidence_id='other-cve', cve_id='CVE-2026-23456', affected=not_affected), now=200)[0]
    assert result.state == State.CONFIRMED_AFFECTED_INSTALLATION
    assert 'CONFLICTING_APPLICABILITY_REVIEW' not in result.reason_codes
    result = graph.apply_vulnerability(vulnerability(evidence_id='conflict', affected=not_affected), now=200)[0]
    assert result.state == State.POTENTIALLY_AFFECTED
    assert 'CONFLICTING_APPLICABILITY_REVIEW' in result.reason_codes
    result = graph.revoke('conflict', **CONTEXT, now=201)[0]
    assert result.state == State.CONFIRMED_AFFECTED_INSTALLATION
    graph.close()


def test_dependency_download_is_not_installed_and_revoked_endpoint_abstains():
    graph = EnterpriseExposureGraph(); graph.register_endpoint(endpoint())
    graph.upsert_asset(asset(state='downloaded'))
    graph.upsert_asset(asset(asset_id='parent', software_id='software:parent', dependency_ids=('a',)))
    results = {r.asset_id: r for r in graph.apply_vulnerability(vulnerability(), now=200)}
    assert results['parent'].state == State.POTENTIALLY_AFFECTED
    graph.upsert_asset(asset(state='installed', revision=2))
    graph.register_endpoint(endpoint().model_copy(update={'enrollment_status': EnrollmentStatus.REVOKED}))
    assert all(not r.installed_confirmed and r.state != State.CONFIRMED_AFFECTED_INSTALLATION for r in graph.assess(**CONTEXT, now=200))
    with pytest.raises(ValueError):
        graph.register_endpoint(endpoint())
    graph.close()


@pytest.mark.parametrize('affected', [
    {'package': 'not-a-package'},
    {'package': {'ecosystem': 'PyPI', 'name': 'demo'}, 'ranges': 'bad'},
    {'package': {'ecosystem': 'PyPI', 'name': 'demo'}, 'versions': [None]},
    {'package': {'ecosystem': 'PyPI', 'name': 'demo'}, 'ranges': [{'type': 'ECOSYSTEM', 'events': ['bad']}]},
])
def test_reject_malformed_osv_without_partial_publication(affected):
    with pytest.raises(ValueError):
        vulnerability(affected=affected)


def test_private_cross_connection_revision_race_is_monotonic(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    path = tmp_path/'private.db'
    a, b = PrivateOrgKnowledgeManager(path), PrivateOrgKnowledgeManager(path)
    a.register_org(org()); a.put(private_record())
    def put(manager, revision):
        try:
            manager.put(private_record(revision=revision))
        except ValueError:
            pass  # Lower revision is rejected if the higher writer won first.
    with ThreadPoolExecutor(max_workers=2) as pool:
        one = pool.submit(put, a, 2); two = pool.submit(put, b, 3)
        one.result(); two.result()
    assert a.query(**CONTEXT, now=200)[0].revision == 3
    a.close(); b.close()


def test_exposure_cross_connection_revision_race_is_monotonic(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    path = tmp_path/'exposure.db'
    a, b = EnterpriseExposureGraph(path), EnterpriseExposureGraph(path)
    a.register_endpoint(endpoint()); a.upsert_asset(asset())
    def put(graph, revision):
        try:
            graph.upsert_asset(asset(revision=revision, version=str(revision)+'.0'))
        except ValueError:
            pass
    with ThreadPoolExecutor(max_workers=2) as pool:
        one = pool.submit(put, a, 2); two = pool.submit(put, b, 3)
        one.result(); two.result()
    assert a.assess(**CONTEXT, now=200)[0].version == '3.0'
    a.close(); b.close()


def test_dependency_and_subgraph_limits_report_incomplete_coverage():
    graph = EnterpriseExposureGraph(max_dependency_nodes=1); graph.register_endpoint(endpoint())
    graph.upsert_asset(asset(asset_id='parent', dependency_ids=('a',), version='3.0'))
    graph.upsert_asset(asset())
    results = {r.asset_id: r for r in graph.apply_vulnerability(vulnerability(), now=200)}
    assert results['parent'].state == State.UNKNOWN
    assert 'DEPENDENCY_COVERAGE_INCOMPLETE' in results['parent'].reason_codes
    tiny = graph.subgraph(**CONTEXT, device_id='device-a', now=200, max_edges=1)
    assert len(tiny['edges']) == 1 and tiny['truncated']
    with pytest.raises(ValueError):
        graph.subgraph(**CONTEXT, device_id='device-a', now=200, max_edges=0)
    graph.close()
