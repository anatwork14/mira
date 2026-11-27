"""Phase 10 measured component qualification, never feature-flag predictions.

Run from repository root: python -m benchmarks.run_phase10_eval
All traffic/data are synthetic. A transport failure stops subsequent Qwen calls.
"""
import argparse
import json
from pathlib import Path
import time
from urllib.request import build_opener, ProxyHandler

from benchmarks.live_common import environment, sha256, summary
from benchmarks.qualify_qwen import observation
from benchmarks.qualify_retrieval import MODES, evaluate, validate_corpus
from mira.ai.classifier import SecurityClassifier, NoRedirect
from mira.embedding import LocalE5
from mira.retrieval import KnowledgeStore, Evidence

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_E5 = Path('/Users/teobun/Desktop/workspace/projects/mira/models/multilingual-e5-small')


def confusion(rows):
    """Unknown predictions remain abstentions, not successful blocks or negatives."""
    matrix = {truth: {pred: 0 for pred in ['SUSPICIOUS', 'BENIGN', 'UNKNOWN']} for truth in ['SUSPICIOUS', 'BENIGN', 'UNKNOWN']}
    for row in rows:
        matrix[row['expected']][row['predicted']] += 1
    positives = sum(r['expected'] == 'SUSPICIOUS' for r in rows)
    negatives = sum(r['expected'] == 'BENIGN' for r in rows)
    return dict(n=len(rows), confusion_matrix=matrix, positive_denominator=positives,
        negative_denominator=negatives, recall=matrix['SUSPICIOUS']['SUSPICIOUS']/positives if positives else None,
        false_positive_rate=matrix['BENIGN']['SUSPICIOUS']/negatives if negatives else None,
        abstentions=sum(r['predicted'] == 'UNKNOWN' for r in rows), rows=rows)


def security(model_call=None):
    corpus = json.loads((ROOT/'benchmarks/qwen_cases_v1.json').read_text())
    rows = []; aborted = model_call is None
    for case in corpus['cases']:
        if aborted:
            pred, valid, latency = 'UNKNOWN', False, None
        else:
            result = model_call(case)
            pred, valid, latency = result.assessment.value, result.valid_schema, result.latency_ms
            if result.reason_code == 'ABSTAIN_MODEL_FAILURE':
                aborted = True
        rows.append(dict(case_id=case['id'], language=case['language'], expected=case['expected'],
            predicted=pred, valid_schema=valid, latency_ms=latency,
            executed=not aborted or latency is not None))
    executed = [r for r in rows if r['executed']]
    return dict(status='MEASURED' if executed else 'OFFLINE', backend='Qwen3.5-0.8B' if executed else 'no-model',
        fixture=corpus['version'], independent_label_review=corpus['label_review'],
        **confusion(rows), executed_calls=len(executed),
        schema_success_rate=sum(r['valid_schema'] for r in executed)/len(executed) if executed else None,
        latency_ms=summary([r['latency_ms'] for r in executed]),
        by_language={lang: confusion([r for r in rows if r['language'] == lang]) for lang in ['en', 'vi']})


def retrieval(encoder):
    corpus = json.loads((ROOT/'benchmarks/retrieval_cases_v1.json').read_text()); validate_corpus(corpus)
    store = KnowledgeStore(embedder=encoder)
    try:
        for d in corpus['documents']:
            store.ingest(Evidence(d['id'],d['scope'],d['text'],d['source'],d['observed_at'],d['expires_at'],d.get('verified',True)),
                         exact_keys=d['exact_keys'],entities=d['entities'],edges=d['edges'])
        for eid in corpus['revoked']: store.revoke(eid)
        results = {}
        for code, mode in MODES.items():
            if encoder is None and mode in {'semantic', 'hybrid', 'hybrid_graph'}:
                results[code] = dict(status='OFFLINE', reason='real E5 unavailable', query_denominator=0)
            else:
                results[code] = dict(status='MEASURED', query_denominator=len(corpus['queries']),
                    **evaluate(store,corpus,config=code,mode=mode,k=3))
        if encoder is not None:
            with store.db: store.db.execute('DELETE FROM edge')
            results['R5_no_edges'] = dict(status='MEASURED', query_denominator=len(corpus['queries']),
                **evaluate(store,corpus,config='R5_no_edges',mode='hybrid_graph',k=3))
        return dict(status='MEASURED' if encoder else 'PARTIAL_OFFLINE', documents=len(corpus['documents']),
                    fixture=corpus['version'], independent_label_review=corpus['label_review'], configs=results)
    finally: store.close()


def temporal():
    from mira.ai.sequences import SequenceDetector
    from mira.contracts import ObservationEvent, Direction
    rows = []
    for name, same_session, tagged, expected in [('attack',True,True,True),('isolated',False,True,False),('proximity',True,False,False)]:
        detector = SequenceDetector()
        first = ObservationEvent(event_id='a',flow_id='a',session_id='s',node_type='RESPONSE',canonical_host='fixture.example',
            direction=Direction.RESPONSE,reason_codes=['PROMPT_INJECTION'] if tagged else [],observed_at=100,expires_at=500)
        second = ObservationEvent(event_id='b',flow_id='b',session_id='s' if same_session else 'other',node_type='REQUEST',canonical_host='fixture.example',
            direction=Direction.REQUEST,reason_codes=['SENSITIVE_TRANSFER'] if tagged else [],observed_at=101,expires_at=500)
        detector.observe(first,now=100); predicted=bool(detector.observe(second,now=101))
        rows.append(dict(case_id=name,expected='SUSPICIOUS' if expected else 'BENIGN',predicted='SUSPICIOUS' if predicted else 'BENIGN'))
    return dict(status='MEASURED', backend='SequenceDetector deterministic', **confusion(rows))


def adaptation():
    store = KnowledgeStore(); rows=[]
    def check(name, expected):
        result=store.search(keys=['software:synthetic'],scope='org-a',mode='exact',now=200)
        observed=bool(result['direct_matches'])
        rows.append(dict(case_id=name,expected_present=expected,observed_present=observed,passed=observed==expected))
    try:
        check('before',False)
        store.ingest(Evidence('e','org-a','Reviewed synthetic fact','fixture',100,300),exact_keys=['software:synthetic'])
        check('after_ingestion',True)
        store.revoke('e');check('after_revocation',False)
        store.ingest(Evidence('expired','org-a','Expired synthetic fact','fixture',1,100),exact_keys=['software:synthetic'])
        check('expired_not_restored',False)
        return dict(status='MEASURED',backend='SQLite KnowledgeStore',n=len(rows),passed=sum(r['passed'] for r in rows),
                    rows=rows,confusion_matrix=None,reason='State-transition checks, not binary attack classification')
    finally: store.close()


def safe_component(call):
    started=time.perf_counter()
    try:
        result=call()
        return dict(status='MEASURED',elapsed_ms=(time.perf_counter()-started)*1000,result=result)
    except Exception as exc: return dict(status='ERROR',error_type=type(exc).__name__,detail=str(exc)[:500])


def run(*, e5_path=DEFAULT_E5, revision='local-unverified-revision', offline=False, skip_qwen=False):
    report=dict(schema_version='phase10-v1',environment=environment(),
        limitations=['Synthetic small component fixtures; labels pending independent review.',
            'No held-out production dataset, confidence intervals, or SOTA claim.',
            'Temporal/adaptation/agent/enterprise runs are deterministic components, not Qwen ablations.',
            'Simulated endpoints do not establish distributed fleet throughput.',
            'Local model hashes identify files; upstream revision is unverified unless supplied.',
            'Qwen is not qualified when --skip-qwen or --offline is set; host qualification remains pending.'])
    encoder=None; started=time.perf_counter()
    try:
        if offline: raise RuntimeError('explicit offline mode')
        encoder=LocalE5(e5_path,revision=revision)
        vector=encoder.encode('qualification query',query=True)
        if len(vector)!=384: raise ValueError('unexpected E5 dimensions')
        report['e5']=dict(status='MEASURED',model_id=encoder.model_id,load_ms=(time.perf_counter()-started)*1000,
            path=str(e5_path),weight_sha256=sha256(Path(e5_path)/'model.safetensors'),dimension=len(vector))
    except Exception as exc:
        encoder=None; report['e5']=dict(status='OFFLINE',error_type=type(exc).__name__,detail=str(exc)[:500])
    client=None
    try:
        if skip_qwen: raise RuntimeError('Qwen probe explicitly skipped; availability not established')
        if offline: raise RuntimeError('explicit offline mode')
        # Single attempt; never start a server, download weights or retry blocked sockets.
        with build_opener(ProxyHandler({}),NoRedirect()).open('http://127.0.0.1:8080/v1/models',timeout=2) as response:
            metadata=json.loads(response.read(65536))
        model_ids=[m['id'] for m in metadata.get('data',[])]
        if not any('qwen' in m.lower() and ('3.5' in m or '3_5' in m) and ('0.8' in m or '0_8' in m) for m in model_ids):
            raise ValueError('server identity does not establish Qwen3.5-0.8B: '+repr(model_ids))
        client=SecurityClassifier(timeout=30)
        report['qwen']=dict(status='AVAILABLE',reported_model_ids=model_ids,identity_verification='server-reported; weight hash not observed')
    except Exception as exc: report['qwen']=dict(status='OFFLINE',error_type=type(exc).__name__,detail=str(exc)[:500])
    def classify(case):
        now=int(time.time())
        return client.classify(observation(case['text']),{'hits':[dict(id='fixture-evidence',scope='*',text=case['evidence'],
            source='synthetic-m35-v1',observed_at=now-1,expires_at=now+3600)]},now=now)
    from benchmarks.run_phase7_eval import run_eval
    from benchmarks.run_phase9_eval import run_e12_endpoint_scale
    report['experiments']={
        '1_security':security(classify if client else None),
        '2_retrieval':retrieval(encoder), '3_temporal':temporal(), '4_adaptation':adaptation(),
        '5_agent':safe_component(run_eval), '6_enterprise':safe_component(run_e12_endpoint_scale)}
    report['experiments']['5_agent']['confusion_matrix']=None
    report['experiments']['5_agent']['denominator_note']='result.total_scenarios; includes non-classification invariants and fallback IntentAssessor'
    report['experiments']['6_enterprise']['confusion_matrix']=None
    report['experiments']['6_enterprise']['denominator_note']='result keys identify simulated endpoint counts; latency measured per operation'
    return report


def write_reports(report, directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    (directory/'phase10_eval_metrics.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    lines=['# Phase 10 benchmark verification','', 'Measured component results; no SOTA claims.', '']
    for name,value in report['experiments'].items():
        lines.append(f"- {name}: {value['status']}; n={value.get('n', value.get('denominator_note', 'see per-mode query denominators'))}")
    for name,value in report['experiments'].items():
        if value.get('confusion_matrix') is not None:
            lines.extend(['', '## '+name, '', 'Rows = reference; columns = prediction. UNKNOWN remains abstention.', '',
                '| Reference | SUSPICIOUS | BENIGN | UNKNOWN |', '|---|---:|---:|---:|'])
            for label,cells in value['confusion_matrix'].items():
                lines.append('| '+label+' | '+' | '.join(str(cells[k]) for k in ['SUSPICIOUS','BENIGN','UNKNOWN'])+' |')
            lines.append(f"n={value['n']}; positive denominator={value['positive_denominator']}; negative denominator={value['negative_denominator']}; recall={value['recall']}; FPR={value['false_positive_rate']}; abstentions={value['abstentions']}.")
        if 'configs' in value:
            lines.extend(['', '## Retrieval rankings', '', '| Mode | Queries | Recall@3 | Precision@3 | MRR@3 | nDCG@3 |', '|---|---:|---:|---:|---:|---:|'])
            for mode,config in value['configs'].items():
                if config['status']=='MEASURED':
                    m=config['summary']['all']
                    lines.append(f"| {mode} | {m['queries']} | {m['recall_at_k']:.4f} | {m['precision_at_k']:.4f} | {m['mrr_at_k']:.4f} | {m['ndcg_at_k']:.4f} |")
        if name=='5_agent' and value['status']=='MEASURED':
            r=value['result'];lines.extend(['',f"Agent invariant checks: {r['passed_scenarios']}/{r['total_scenarios']}; heuristic IntentAssessor, no Qwen call."])
        if name=='6_enterprise' and value['status']=='MEASURED':
            lines.extend(['', '## Simulated enterprise operations', '', '| Endpoints | Total ms | p95 ms |', '|---|---:|---:|'])
            for count,m in value['result'].items():
                lines.append(f"| {count} | {m['total_ms']} | {m['p95_ms']} |")
    lines.extend(['','## Runtime availability','',json.dumps({k:report[k] for k in ['e5','qwen']},ensure_ascii=False,indent=2),
                  '', '## Limitations','', *['- '+s for s in report['limitations']],
                  '', 'Confusion matrices, abstentions, EN/VI breakdowns, denominators, raw per-case results and provenance are in phase10_eval_metrics.json.'])
    (directory/'PHASE10_BENCHMARK_VERIFICATION.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--e5-path',type=Path,default=DEFAULT_E5)
    parser.add_argument('--revision',default='local-unverified-revision')
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--skip-qwen',action='store_true')
    parser.add_argument('--output',type=Path,default=ROOT/'reports')
    args=parser.parse_args()
    result=run(e5_path=args.e5_path,revision=args.revision,offline=args.offline,skip_qwen=args.skip_qwen)
    write_reports(result,args.output)
    print(json.dumps({k:v['status'] for k,v in result['experiments'].items()}))
