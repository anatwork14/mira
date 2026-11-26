import pytest
from mira.retrieval import Evidence, KnowledgeStore, normalize_key, RELATIONS, ENTITY_TYPES, MODES
from mira.knowledge.updater import KnowledgeRecord, IncrementalUpdater


def record(id='a',text='synthetic fact',key='domain:tool.example',**kwargs):
    return KnowledgeRecord(Evidence(id,'demo',text,'synthetic',1,2000),exact_keys=(key,),**kwargs)


@pytest.fixture
def store():
    s=KnowledgeStore()
    yield s
    s.close()


def test_all_entity_and_relation_types():
    for kind in ENTITY_TYPES-{'domain','origin','url','ip','cve','artifact'}:
        assert normalize_key(kind+':Example')==kind+':Example'
    assert normalize_key('origin:HTTPS://BÜCHER.example.:443/')=='origin:https://xn--bcher-kva.example'
    assert normalize_key('url:https://EXAMPLE.org:443/A?b=2')=='url:https://example.org/A?b=2'
    assert normalize_key('ip:2001:0db8::1')=='ip:2001:db8::1'
    assert normalize_key('artifact:SHA256:'+'A'*64)=='artifact:sha256:'+'a'*64
    assert {'HOSTED_ON','DISTRIBUTES','OFFICIAL_SOURCE_FOR','VERSION_OF','PUBLISHED_BY','AFFECTED_BY','FIXED_IN','GOVERNED_BY','RESTRICTED_BY','APPLIES_TO','SUPPORTED_BY','MITIGATED_BY'}<=RELATIONS
    for key in ['origin:https://example.org/path','origin:https://example.org/?x=1','url:https://user:secret@example.org','url:https://a.example/#fragment','url:https://a.example/\nx','ip:fe80::1%en0','domain:a.example..','origin:ftp://a.example','artifact:sha256:123','url:https://a.example\\b/']:
        with pytest.raises(ValueError):
            normalize_key(key)


def test_graph_provenance_not_transitive_trust(store):
    store.ingest(Evidence('hosting','demo','shared host relation','fixture',1,2000),exact_keys=['domain:cdn.example'],edges=[('domain:cdn.example','DISTRIBUTES','software:editor')])
    store.ingest(Evidence('official','demo','separate official relation','fixture',1,2000),edges=[('software:editor','PUBLISHED_BY','publisher:example')])
    result=store.search(scope='demo',mode='graph',keys=['domain:cdn.example'],now=1000)
    assert {h['id'] for h in result['hits']}=={'hosting','official'}
    other=next(h for h in result['hits'] if h['id']=='official')
    assert not other['exact_keys'] and other['graph_path'][0]['evidence_id']=='hosting'
    assert 'trust_score' not in other and 'identity_verified' not in other
    store.revoke('hosting')
    assert not store.search(scope='demo',mode='graph',keys=['domain:cdn.example'],now=1000)['hits']


def test_preserve_all_modes(store):
    class Encoder:
        model_id='synthetic'
        def encode(self,text,*,query): return [1.,0.]
    store.embedder=Encoder()
    for relation in sorted(RELATIONS):
        store.ingest(Evidence(relation,'demo','synthetic software graph','fixture',1,2000),exact_keys=['software:editor'],edges=[('software:editor',relation,'policy:one')])
    for mode in MODES:
        assert store.search('software',scope='demo',mode=mode,keys=['software:editor'],now=1000)['hits']


def test_incremental_dedup_atomicity_and_targeted_cache(store):
    u=IncrementalUpdater(store)
    first=u.apply('first',[record()])
    u.cache_put('target',{'status':'old'},scope='demo',dependencies=['domain:tool.example'],expires_at=3000)
    u.cache_put('other',{'status':'keep'},scope='demo',dependencies=['domain:other.example'],expires_at=3000)
    assert u.apply('duplicate',[record()]).version==first.version
    assert u.apply('first',[record()]).replayed
    with pytest.raises(ValueError,match='reused'):
        u.apply('first',[record(text='changed')])
    changed=u.apply('changed',[record(text='new fact')])
    assert changed.invalidated_cache_keys==( ('demo','target'), )
    assert u.cache_get('target',scope='demo',now=1000) is None
    assert u.cache_get('other',scope='demo',now=1000)=={'status':'keep'}
    assert u.cache_get('other',scope='private',now=1000) is None
    before=store.db.execute('SELECT version FROM revision').fetchone()[0]
    with pytest.raises(ValueError):
        u.apply('invalid',[record('new'),record('bad',edges=(('software:x','UNKNOWN_RELATION','software:y'),))])
    assert store.db.execute('SELECT version FROM revision').fetchone()[0]==before
    assert not store.db.execute("SELECT 1 FROM evidence WHERE id='new'").fetchone()
    assert not store.db.execute("SELECT 1 FROM knowledge_operations WHERE id='invalid'").fetchone()


def test_rollback_monotonic_revocation_and_tamper(store):
    u=IncrementalUpdater(store)
    first=u.apply('first',[record(),record('b',key='software:other')])
    second=u.apply('second',[record(text='new fact')])
    u.apply('revoke',revocations=['b'])
    u.cache_put('cached',{},scope='demo',dependencies=['evidence:a'],expires_at=3000)
    restored=u.rollback(first.version,operation_id='restore')
    assert restored.version>second.version
    assert store.db.execute("SELECT text FROM evidence WHERE id='a'").fetchone()[0]=='synthetic fact'
    assert not store.db.execute("SELECT 1 FROM evidence WHERE id='b'").fetchone()
    assert u.cache_get('cached',scope='demo',now=1000) is None
    assert u.rollback(first.version,operation_id='restore').replayed
    with pytest.raises(ValueError,match='revoked'):
        u.apply('resurrect',[record('b')])
    with store.db:
        store.db.execute("UPDATE knowledge_checkpoints SET digest='tamper' WHERE version=?",(first.version,))
    with pytest.raises(ValueError,match='digest'):
        u.rollback(first.version,operation_id='tampered')


def test_cache_expiry_and_cursor_compare_and_swap(store):
    u=IncrementalUpdater(store)
    u.apply('cursor',[record()],cursor=('source','1'))
    u.cache_put('bound',{},scope='demo',dependencies=['evidence:a'],expires_at=9999)
    assert u.cache_get('bound',scope='demo',now=2000) is None
    with pytest.raises(ValueError,match='cursor conflict'):
        u.apply('stale',[],cursor=('source','2'),expected_cursor='0')
    assert u.apply('next',[],cursor=('source','2'),expected_cursor='1').changed_ids==()


def test_direct_revocation_cannot_be_undone_by_rollback(store):
    u=IncrementalUpdater(store)
    checkpoint=u.apply('first',[record()])
    store.revoke('a')
    u.rollback(checkpoint.version,operation_id='restore')
    assert not store.db.execute("SELECT 1 FROM evidence WHERE id='a'").fetchone()


def test_cache_rechecks_direct_revocation_and_record_changes(store):
    u=IncrementalUpdater(store)
    u.apply('first',[record()])
    u.cache_put('direct',{},scope='demo',dependencies=['domain:tool.example'],expires_at=1500)
    store.revoke('a')
    assert u.cache_get('direct',scope='demo',now=1000) is None


def test_persistent_checkpoints_and_feed_metadata(tmp_path):
    path=tmp_path/'knowledge.db'
    store=KnowledgeStore(path)
    u=IncrementalUpdater(store)
    first=u.apply('first',[record(metadata={'license':'CC0-synthetic'})])
    u.apply('second',[record(text='replacement')])
    store.close()
    store=KnowledgeStore(path)
    u=IncrementalUpdater(store)
    restored=u.rollback(first.version,operation_id='after-reopen')
    assert restored.version>first.version
    assert store.db.execute("SELECT text FROM evidence WHERE id='a'").fetchone()[0]=='synthetic fact'
    assert 'CC0-synthetic' in store.db.execute('SELECT payload FROM knowledge_metadata').fetchone()[0]
    store.close()


def test_targeted_invalidation_respects_scope(store):
    u=IncrementalUpdater(store)
    u.apply('first',[record()])
    for scope in ['demo','private']:
        u.cache_put('same-key',{'scope':scope},scope=scope,dependencies=['domain:tool.example'],expires_at=1500)
    changed=u.apply('change',[record(text='new')])
    assert changed.invalidated_cache_keys==(('demo','same-key'),)
    assert u.cache_get('same-key',scope='private',now=1000)=={'scope':'private'}
