import copy
import json
from dataclasses import replace
from pathlib import Path
import pytest
from mira.contracts import DownloadFeatures, VulnerabilityStatus as Status
from mira.knowledge.feeds import OSVAdapter, KEVAdapter, NVDAdapter, CVEAdapter, EPSSAdapter, FeedProvenance, FeedCache
from mira.knowledge.whitelist import WhitelistImporter
from mira.knowledge.resolver import EntityResolver
from mira.knowledge.updater import IncrementalUpdater
from mira.knowledge.vulnerability import assess_vulnerabilities, compare_versions, UnsupportedVersion
from mira.retrieval import KnowledgeStore


@pytest.fixture
def store():
    s=KnowledgeStore()
    yield s
    s.close()


def provenance(**kw):
    return FeedProvenance(**dict(source_reference='fixture:synthetic-public',license='CC0-1.0 (synthetic fixtures only)',retrieved_at=100,expires_at=2000,synthetic=True,**kw))


def osv(**kw):
    data=dict(id='CVE-2026-9999',modified='2026-01-01T00:00:00Z',summary='Synthetic version-specific issue',
              affected=[dict(package=dict(ecosystem='PyPI',name='example-tool'),ranges=[dict(type='ECOSYSTEM',events=[{'introduced':'1.0'},{'fixed':'1.2'}])])])
    data.update(kw)
    return data


def assess(records,version='1.1',**kw):
    opts=dict(ecosystem='PyPI',package_name='example-tool',records=[replace(r,reviewed=True) for r in records],scope='demo',now=1000,package_identity_verified=True)
    opts.update(kw)
    return assess_vulnerabilities('software:example',version,**opts)


def test_osv_cache_dedup_stale_and_offline_roundtrip(store):
    cache=FeedCache(store)
    first=cache.ingest(OSVAdapter(),osv(),provenance(),operation_id='first',reviewed=True,cursor='one')
    assert cache.ingest(OSVAdapter(),osv(),provenance(),operation_id='first',reviewed=True,cursor='one').replayed
    assert cache.ingest(OSVAdapter(),osv(),provenance(),operation_id='same',reviewed=True).version==first.version
    records=cache.records(scope='demo',now=1000)
    assert len(records)==1 and records[0].provenance.license.startswith('CC0')
    assert cache.records(scope='demo',now=2000)==[]
    assert records[0].digest==OSVAdapter().parse(osv(),provenance())[0].digest
    with pytest.raises(ValueError,match='out-of-order'):
        cache.ingest(OSVAdapter(),osv(modified='2025-12-01T00:00:00Z'),provenance(),operation_id='old',reviewed=True)
    with pytest.raises(ValueError,match='review'):
        cache.ingest(OSVAdapter(),osv(),provenance(),operation_id='unreviewed')
    with pytest.raises(ValueError):
        cache.ingest(OSVAdapter(),osv(affected=[dict(package={'name':'bad'})]),provenance(),operation_id='bad',reviewed=True)
    assert len(cache.records(scope='demo',now=1000))==1


def test_feed_withdrawal_and_rollback_preserve_revocation(store):
    cache=FeedCache(store)
    first=cache.ingest(OSVAdapter(),osv(),provenance(),operation_id='first',reviewed=True)
    cache.ingest(OSVAdapter(),osv(modified='2026-02-01T00:00:00Z',withdrawn='2026-02-01T00:00:00Z'),provenance(),operation_id='withdrawn',reviewed=True)
    cache.updater.rollback(first.version,operation_id='restore-old')
    assert cache.records(scope='demo',now=1000)==[]
    with pytest.raises(ValueError,match='revoked'):
        cache.ingest(OSVAdapter(),osv(modified='2026-03-01T00:00:00Z'),provenance(),operation_id='resurrect',reviewed=True)


def signals():
    p=provenance()
    kev=KEVAdapter().parse(dict(catalogVersion='synthetic-v1',dateReleased='2026-01-01T00:00:00Z',count=1,vulnerabilities=[dict(cveID='CVE-2026-9999',shortDescription='Synthetic KEV record',vendorProject='Example',product='Tool',dateAdded='2026-01-01',requiredAction='Apply verified update')]),p)
    epss=EPSSAdapter().parse({'data':[dict(cve='CVE-2026-9999',epss='0.42',percentile='0.95',date='2026-01-01')]},p)
    nvd=NVDAdapter().parse({'vulnerabilities':[{'cve':dict(id='CVE-2026-9999',lastModified='2026-01-01T00:00:00Z',metrics={'cvssMetricV31':[{'cvssData':{'baseScore':7.5}}]},configurations=[],descriptions=[])}]},p)
    return kev,epss,nvd


def test_separate_cvss_epss_kev_and_no_scores_as_applicability():
    base=OSVAdapter().parse(osv(),provenance())
    kev,epss,nvd=signals()
    result=assess(base+kev+epss+nvd)
    assert result.status==Status.CONFIRMED_AFFECTED
    assert result.cvss_score==7.5 and result.epss_score==.42 and result.in_kev
    assert result.fixed_versions==['1.2']
    assert assess(kev+epss).status==Status.INSUFFICIENT_EVIDENCE
    assert assess(nvd).status==Status.UNKNOWN_APPLICABILITY
    assert assess(base,'1.2').status==Status.CONFIRMED_NOT_AFFECTED
    assert assess(base,'0.9').status==Status.CONFIRMED_NOT_AFFECTED
    assert assess(base,'').status==Status.UNKNOWN_VERSION
    assert assess(base,'latest').status==Status.UNKNOWN_VERSION
    assert assess(base,package_identity_verified=False).status==Status.UNKNOWN_APPLICABILITY
    assert assess(base,package_name='different-tool').status==Status.INSUFFICIENT_EVIDENCE
    assert assess(base,now=2000).status==Status.INSUFFICIENT_EVIDENCE


@pytest.mark.parametrize('a,b,ecosystem,expected',[
    ('1.10','1.9','PyPI',1),('1.0rc1','1.0','PyPI',-1),('1!1.0','2.0','PyPI',1),
    ('1.0.0-beta.2','1.0.0-beta.11','npm',-1),('1.0.0-rc.1','1.0.0','npm',-1),
    ('1.0.0+build','1.0.0+other','crates.io',0),('v1.2.3','v1.2.4','Go',-1),
])
def test_ecosystem_version_ordering(a,b,ecosystem,expected):
    assert compare_versions(a,b,ecosystem)==expected


@pytest.mark.parametrize('a,ecosystem',[('1.0','npm'),('1.0.0-01','npm'),('1:2.3-4','Debian'),('1.0.Final','Maven'),('1٢.0.0','npm')])
def test_unsupported_version_never_lexically_compared(a,ecosystem):
    with pytest.raises(UnsupportedVersion):
        compare_versions(a,a,ecosystem)


def test_osv_multiple_intervals_last_affected_limit_and_git():
    item=osv()
    affected=item['affected'][0]
    affected['ranges'][0]['events']=[{'introduced':'1.0'},{'fixed':'1.2'},{'introduced':'2.0'},{'last_affected':'2.3'}]
    records=OSVAdapter().parse(item,provenance())
    assert assess(records,'1.5').status==Status.CONFIRMED_NOT_AFFECTED
    assert assess(records,'2.3').status==Status.CONFIRMED_AFFECTED
    assert assess(records,'2.4').status==Status.CONFIRMED_NOT_AFFECTED
    affected['ranges'][0]['events']=[{'introduced':'0'},{'limit':'3.0'}]
    assert assess(OSVAdapter().parse(item,provenance()),'3.0').status==Status.UNKNOWN_APPLICABILITY
    affected['ranges'][0]['type']='GIT'
    assert assess(OSVAdapter().parse(item,provenance())).status==Status.UNKNOWN_APPLICABILITY
    affected['ranges'][0]['events']=[{'introduced':'2.0'},{'fixed':'1.0'}]
    affected['ranges'][0]['type']='ECOSYSTEM'
    assert assess(OSVAdapter().parse(item,provenance())).status==Status.UNKNOWN_APPLICABILITY


def test_cve_json_collection_identity_and_custom_version_abstain():
    payload=dict(cveMetadata=dict(cveId='CVE-2026-9999',state='PUBLISHED',dateUpdated='2026-01-01T00:00:00Z'),containers={'cna':{'affected':[dict(vendor='Synthetic',product='Tool',packageName='example-tool',collectionURL='https://pypi.org',defaultStatus='unaffected',versions=[dict(version='1.0',lessThan='1.2',versionType='python',status='affected')])]}})
    records=CVEAdapter().parse(payload,provenance())
    assert assess(records).status==Status.CONFIRMED_AFFECTED
    assert assess(records,'1.2').status==Status.CONFIRMED_NOT_AFFECTED
    payload['containers']['cna']['affected'][0]['versions'][0]['versionType']='custom'
    assert assess(CVEAdapter().parse(payload,provenance())).status==Status.UNKNOWN_APPLICABILITY
    del payload['containers']['cna']['affected'][0]['packageName']
    assert assess(CVEAdapter().parse(payload,provenance())).status==Status.UNKNOWN_APPLICABILITY


def test_nvd_exact_cpe_bounds_and_complex_expression_unknown():
    cpe='cpe:2.3:a:example:tool:*:*:*:*:*:*:*:*'
    payload=dict(id='CVE-2026-9999',lastModified='2026-01-01T00:00:00Z',configurations=[dict(nodes=[dict(operator='OR',cpeMatch=[dict(vulnerable=True,criteria=cpe,versionStartIncluding='1.0',versionEndExcluding='1.2')])])])
    assert assess(NVDAdapter().parse(payload,provenance()),cpe=cpe).status==Status.CONFIRMED_AFFECTED
    assert assess(NVDAdapter().parse(payload,provenance()),'1.2',cpe=cpe).status==Status.CONFIRMED_NOT_AFFECTED
    assert assess(NVDAdapter().parse(payload,provenance())).status==Status.UNKNOWN_APPLICABILITY
    payload['configurations'][0]['nodes'][0]['operator']='AND'
    assert assess(NVDAdapter().parse(payload,provenance()),cpe=cpe).status==Status.UNKNOWN_APPLICABILITY


def test_epss_csv_and_validation():
    parsed=EPSSAdapter().parse('#model_version:synthetic\ncve,epss,percentile\nCVE-2026-9999,0.42,0.95\n',provenance())
    assert parsed[0].data['epss_score']==.42
    for invalid in ['NaN','1.1','-1']:
        with pytest.raises(ValueError):
            EPSSAdapter().parse({'data':[dict(cve='CVE-2026-9999',epss=invalid,percentile='0.5')]},provenance())
    with pytest.raises(ValueError):
        FeedProvenance('https://example.org/data','',1,2000)


def publish(store,rows,reviewed=True):
    importer=WhitelistImporter()
    listings=importer.parse(rows,format='json',reviewed=reviewed)
    IncrementalUpdater(store).apply('whitelist-'+str(store.db.execute('SELECT version FROM revision').fetchone()[0]),importer.records(listings,provenance()))
    return listings


def listing(id='editor',**kw):
    row=dict(software_id=id,name='Synthetic '+id,publisher='Example',version='1.2.3',domains=['apps.example'],verified=True,official_source=True)
    row.update(kw)
    return row


def test_whitelist_mapping_distinct_dimensions_and_public_fixture(store):
    importer=WhitelistImporter({'software_id':'ID','name':'Product','approved':'Allowed','verified':'Reviewed'})
    items=importer.parse('ID,Product,Allowed,Reviewed\na,Example,true,true\n',format='csv')
    assert items[0].listed and items[0].approved and not items[0].eligible and not items[0].verified
    assert items[0].verification_claimed and items[0].technical_assessment=='UNKNOWN'
    with pytest.raises(ValueError):
        importer.parse('ID,Product,Allowed\na,Example,maybe\n',format='csv')
    fixtures=json.loads(Path('mira/knowledge/fixtures/software_whitelist.json').read_text())
    publish(store,fixtures)
    resolved=EntityResolver(store).resolve('https://editor.example/download',scope='demo',now=1000)
    assert resolved.software_id=='software:demo-editor' and resolved.identity_verified
    assert resolved.resolved_version=='UNKNOWN' # Domain identity is not release/artifact identity.


@pytest.mark.parametrize('hosting',['shared','cdn','mirror'])
def test_shared_cdn_mirror_and_declared_metadata_never_verify(store,hosting):
    publish(store,[listing(hosting=hosting)])
    resolver=EntityResolver(store)
    result=resolver.resolve('https://apps.example/download',scope='demo',now=1000,download=DownloadFeatures(declared_version='99.0'))
    assert result.software_id=='software:editor' and not result.identity_verified and not result.official_source
    assert result.resolved_version=='UNKNOWN'
    result=resolver.resolve('https://unrelated.example/',scope='demo',now=1000,download=DownloadFeatures(declared_product='Synthetic editor'))
    assert result.resolution_method=='lexical_candidate' and not result.identity_verified and result.software_id is None
    assert resolver.resolve('https://apps.example/',scope='private',now=1000).software_id=='software:editor' # global fixture, still unverified
    assert resolver.resolve('https://apps.example/',scope='demo',now=2000).candidate_ids==[]


def test_multi_product_exact_url_and_digest_disambiguation(store):
    digest='a'*64
    publish(store,[listing(urls=['https://apps.example/editor'],artifact_sha256=digest),listing('viewer')])
    resolver=EntityResolver(store)
    assert resolver.resolve('https://apps.example/',scope='demo',now=1000).software_id is None
    exact=resolver.resolve('https://apps.example/editor',scope='demo',now=1000)
    assert exact.software_id=='software:editor' and exact.official_source
    hashed=resolver.resolve('https://apps.example/',scope='demo',now=1000,download=DownloadFeatures(artifact_sha256=digest))
    assert hashed.identity_verified and hashed.resolved_version=='1.2.3'
    assert not hashed.official_source # Digest integrity does not turn the shared host into an official source.


def test_unreviewed_listing_cannot_verify_identity(store):
    publish(store,[listing(approved=True)],reviewed=False)
    result=EntityResolver(store).resolve('https://apps.example/',scope='demo',now=1000)
    assert result.software_id=='software:editor' and not result.identity_verified and not result.official_source


def test_revoked_identity_and_technical_evidence(store):
    publish(store,[listing()])
    resolver=EntityResolver(store)
    assert resolver.resolve('https://apps.example/',scope='demo',now=1000).identity_verified
    eid=store.db.execute('SELECT id FROM evidence').fetchone()[0]
    IncrementalUpdater(store).apply('revoke',revocations=[eid])
    assert resolver.resolve('https://apps.example/',scope='demo',now=1000).candidate_ids==[]


def test_unreviewed_feed_cannot_confirm_vulnerability():
    raw=OSVAdapter().parse(osv(),provenance())
    result=assess_vulnerabilities('software:example','1.1',ecosystem='PyPI',package_name='example-tool',records=raw,scope='demo',now=1000,package_identity_verified=True)
    assert result.status==Status.INSUFFICIENT_EVIDENCE


def test_feed_batch_failure_is_atomic(store):
    cache=FeedCache(store)
    invalid=osv(id='CVE-2026-8888',affected=[dict(package=dict(ecosystem='PyPI',name='other'),ranges=[dict(type='ECOSYSTEM',events=['not-an-event'])])])
    with pytest.raises(ValueError):
        cache.ingest(OSVAdapter(),[osv(),invalid],provenance(),operation_id='bad-batch',reviewed=True)
    assert not cache.records(scope='demo',now=1000)


def test_feed_scopes_do_not_overwrite_each_other(store):
    cache=FeedCache(store)
    for scope in ['demo','private']:
        p=replace(provenance(),scope=scope)
        cache.ingest(OSVAdapter(),osv(),p,operation_id='scope-'+scope,reviewed=True)
    demo=cache.records(scope='demo',now=1000)
    private=cache.records(scope='private',now=1000)
    assert len(demo)==len(private)==1
    assert demo[0].evidence_id!=private[0].evidence_id


def test_unchanged_feed_does_not_refresh_expiry(store):
    cache=FeedCache(store)
    cache.ingest(OSVAdapter(),osv(),provenance(),operation_id='first',reviewed=True)
    refreshed=replace(provenance(),retrieved_at=1500,expires_at=3000)
    cache.ingest(OSVAdapter(),osv(),refreshed,operation_id='unchanged',reviewed=True)
    assert not cache.records(scope='demo',now=2001)
    with pytest.raises(ValueError,match='provenance changed'):
        cache.ingest(OSVAdapter(),osv(),replace(provenance(),license='Changed-license'),operation_id='changed-license',reviewed=True)
