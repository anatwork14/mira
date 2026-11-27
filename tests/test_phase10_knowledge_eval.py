"""Offline regression tests; encoder/model doubles are never live benchmark evidence."""
import json
from types import SimpleNamespace
import pytest
from mira.enterprise.catalog import ReviewedSoftwareCatalog
from mira.knowledge.bootstrap import SOFTWARE
from benchmarks.run_phase10_eval import confusion, security, temporal, adaptation, retrieval, write_reports


class Encoder:
    model_id='test-only-encoder'
    def __init__(self): self.calls=[]
    def encode(self,text,*,query):
        self.calls.append((text,query));return [1.,0.]


def test_production_catalog_coverage_and_guidance_only_embeddings():
    encoder=Encoder();c=ReviewedSoftwareCatalog(observed_at=100,expires_at=1000,embedder=encoder)
    report=c.coverage_report(now=200)
    assert report['software']>=100 and len(report['by_category'])==13
    assert all(v>=5 for v in report['by_category'].values())
    assert report['guidance_by_language']=={'en':16,'vi':16}
    assert len(encoder.calls)==report['embedded_guidance']==32
    assert report['embedded_exact_facts']==report['embedded_relationships']==0
    assert all(not query for _,query in encoder.calls)
    assert len({r['entity_id'] for r in c.export_public(now=200)})==report['software']
    allowed={row[4] for row in SOFTWARE}
    for fact in c.export_public(now=200):
        assert fact['official_url'] is None or fact['official_url'] in allowed
        assert fact['approved'] is False and fact['authorization']=='UNKNOWN'
        for src,rel,dst in c.relationships(fact['entity_id'],now=200):
            if rel=='OFFICIAL_SOURCE_FOR': assert src.removeprefix('url:') in allowed
            assert not src.startswith('domain:')
    assert report['reviewed_official_sources']==7 and report['missing_official_sources']>=93
    assert c.search_guidance('ủy quyền',now=200)
    assert c.search_guidance('dependency identity',now=200)
    calls=len(encoder.calls)
    for value in ['domain:example.com','CVE-2026-12345','a'*64,'software:rust','https://example.com']:
        assert not c.search_guidance(value,now=200,semantic=True)
    assert len(encoder.calls)==calls
    assert not c.export_public(now=1000)
    c.close()


def test_confusion_abstention_denominators_are_honest():
    rows=[dict(expected='SUSPICIOUS',predicted='UNKNOWN'),dict(expected='SUSPICIOUS',predicted='SUSPICIOUS'),
          dict(expected='BENIGN',predicted='SUSPICIOUS')]
    m=confusion(rows)
    assert m['n']==3 and m['positive_denominator']==2 and m['negative_denominator']==1
    assert m['recall']==.5 and m['false_positive_rate']==1 and m['abstentions']==1
    assert sum(sum(r.values()) for r in m['confusion_matrix'].values())==3
    assert confusion([])['recall'] is None


def test_offline_is_not_measured_success_or_fake_qwen():
    result=security()
    assert result['status']=='OFFLINE' and result['executed_calls']==0
    assert result['schema_success_rate'] is None
    assert result['abstentions']==result['n'] and result['recall']==0
    for code,value in retrieval(None)['configs'].items():
        if code in {'R2','R3','R5'}:
            assert value['status']=='OFFLINE' and value['query_denominator']==0
        else:
            assert value['query_denominator']>0


def test_transport_abort_is_not_retried_or_relabelled():
    calls=[]
    def fail(case):
        calls.append(case['id'])
        return SimpleNamespace(assessment=SimpleNamespace(value='UNKNOWN'),valid_schema=False,
                               latency_ms=1.,reason_code='ABSTAIN_MODEL_FAILURE')
    result=security(fail)
    assert len(calls)==result['executed_calls']==1
    assert result['abstentions']==result['n']
    assert result['schema_success_rate']==0


def test_temporal_and_adaptation_execute_actual_components():
    t=temporal();a=adaptation()
    assert t['n']==3 and t['confusion_matrix']['BENIGN']['BENIGN']==2
    assert t['confusion_matrix']['SUSPICIOUS']['SUSPICIOUS']==1
    assert a['n']==a['passed']==4 and a['confusion_matrix'] is None
    assert [r['observed_present'] for r in a['rows']]==[False,True,False,False]


def test_reports_serialize_denominators_and_limitations(tmp_path):
    report=dict(e5={'status':'OFFLINE'},qwen={'status':'OFFLINE'},limitations=['No SOTA claims'],
                experiments={'1_security':security()})
    write_reports(report,tmp_path)
    result=json.loads((tmp_path/'phase10_eval_metrics.json').read_text())
    assert result['experiments']['1_security']['executed_calls']==0
    assert 'No SOTA claims' in (tmp_path/'PHASE10_BENCHMARK_VERIFICATION.md').read_text()
