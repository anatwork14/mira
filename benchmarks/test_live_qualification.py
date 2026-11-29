"""Offline harness tests. Synthetic encoders/transports here are NOT live qualification."""
import json
import math
from pathlib import Path
from unittest.mock import patch
import pytest
from benchmarks.live_common import ranking_metrics, summary
from benchmarks.qualify_retrieval import validate_corpus, evaluate, MODES
from mira.retrieval import Evidence, KnowledgeStore
from scripts.download_models import location, verify, digest, download
from mira.ai.runtime import wait_ready
from urllib.error import URLError


def test_known_ranking_metrics():
    m=ranking_metrics(['noise','a'],{'a':3,'b':1},3)
    assert m['recall_at_k']==.5
    assert m['precision_at_k']==pytest.approx(1/3)
    assert m['mrr_at_k']==.5
    assert m['ndcg_at_k']==pytest.approx((7/math.log2(3))/(7+1/math.log2(3)))
    assert ranking_metrics([],{'a':1},5)==dict(recall_at_k=0,precision_at_k=0,mrr_at_k=0,ndcg_at_k=0)
    assert ranking_metrics(['a','b'],{'a':3,'b':1},2)['ndcg_at_k']==1
    with pytest.raises(ValueError):
        ranking_metrics(['a','a'],{'a':1},2)
    assert summary([])['p95'] is None
    assert summary([0,10])['p95']==9.5


def fake_lock(tmp_path):
    models={}
    for key,names in [('qwen',['model-Q4_K_M.gguf','model-Q8_0.gguf']),('e5',['model.safetensors','config.json','modules.json','tokenizer_config.json'])]:
        from scripts.download_models import REPOS
        files=[]
        for name in names:
            path=tmp_path/key/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(b'offline-test-artifact')
            files.append(dict(path=name,size=path.stat().st_size,sha256=digest(path)))
        models[key]=dict(repo=REPOS[key],revision='a'*40,files=files)
    return dict(models=models)


def test_offline_hash_integrity(tmp_path):
    lock=fake_lock(tmp_path)
    verify(lock,tmp_path)
    (tmp_path/'e5'/'config.json').write_text('tampered')
    with pytest.raises(ValueError):
        verify(lock,tmp_path)
    with pytest.raises(ValueError):
        location(tmp_path,'../escape')
    with pytest.raises(ValueError):
        location(tmp_path,'/absolute')


def test_no_sandbox_retry():
    with patch('mira.ai.runtime.build_opener') as build:
        build.return_value.open.side_effect=URLError(PermissionError(1,'Operation not permitted'))
        with pytest.raises(URLError):
            wait_ready('http://127.0.0.1:8080')
        assert build.return_value.open.call_count==1


def test_corpus_and_six_mode_wiring():
    corpus=json.loads(Path('benchmarks/retrieval_cases_v1.json').read_text())
    validate_corpus(corpus)
    class FixtureEncoder:
        model_id='fixture-not-live'
        def encode(self,text,*,query):
            return [1.,0.]
    store=KnowledgeStore(embedder=FixtureEncoder())
    try:
        for d in corpus['documents']:
            store.ingest(Evidence(d['id'],d['scope'],d['text'],d['source'],d['observed_at'],d['expires_at'],d.get('verified',True)),exact_keys=d['exact_keys'],entities=d['entities'],edges=d['edges'])
        for id in corpus['revoked']:
            store.revoke(id)
        for config,mode in MODES.items():
            result=evaluate(store,corpus,config=config,mode=mode,k=5)
            assert result['summary']['en']['queries']==10
            assert result['summary']['vi']['queries']==10
        graph=evaluate(store,corpus,config='R5',mode='hybrid_graph',k=5)
        assert any(hit for row in graph['rows'] for hit in row['graph_paths'].values())
    finally:
        store.close()


def test_download_rejects_wrong_upstream_hash(tmp_path):
    import io
    from scripts.download_models import REPOS
    lock={'models':{'qwen':{'repo':REPOS['qwen'],'revision':'a'*40,'files':[{'path':'test.gguf','size':4,'sha256':'0'*64}]}}}
    class Opener:
        def open(self,*args,**kwargs):
            return io.BytesIO(b'fake')
    with patch('scripts.download_models.build_opener',return_value=Opener()):
        with pytest.raises(ValueError,match='SHA256 mismatch'):
            download(lock,tmp_path)
    assert not (tmp_path/'qwen'/'test.gguf').exists()


def test_small_git_files_receive_verified_sha256(tmp_path):
    import hashlib
    import io
    from scripts.download_models import REPOS
    content=b'{}'
    blob=hashlib.sha1(b'blob 2\0'+content).hexdigest()
    lock={'models':{'e5':{'repo':REPOS['e5'],'revision':'a'*40,'files':[{'path':'config.json','size':2,'sha256':None,'git_blob':blob}]}}}
    class Opener:
        def open(self,*args,**kwargs):
            return io.BytesIO(content)
    # Stub only final completeness validation to isolate upstream Git blob verification.
    with patch('scripts.download_models.build_opener',return_value=Opener()), patch('scripts.download_models.verify'):
        download(lock,tmp_path)
    assert lock['models']['e5']['files'][0]['sha256']==hashlib.sha256(content).hexdigest()
