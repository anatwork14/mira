"""M36: real LocalE5, frozen EN/VI qrels, six retrieval modes and graph ablation."""
import argparse
import json
from pathlib import Path
import tempfile
import time
from benchmarks.live_common import PeakRSS, environment, sha256, summary, ranking_metrics, write_report
from mira.embedding import LocalE5
from mira.retrieval import Evidence, KnowledgeStore
from scripts.download_models import verify

MODES = {'R0':'exact','R1':'lexical','R2':'semantic','R3':'hybrid','R4':'graph','R5':'hybrid_graph'}


def validate_corpus(corpus):
    if corpus.get('synthetic') is not True or not corpus['documents'] or not corpus['queries']:
        raise ValueError('synthetic labeled corpus required')
    ids = [d['id'] for d in corpus['documents']]
    if len(set(ids)) != len(ids) or len({q['id'] for q in corpus['queries']}) != len(corpus['queries']):
        raise ValueError('duplicate document/query IDs')
    if {q['language'] for q in corpus['queries']} != {'en','vi'}:
        raise ValueError('EN and VI queries required')
    for q in corpus['queries']:
        if not set(q['relevance']) <= set(ids):
            raise ValueError('qrels reference absent documents')
        ranking_metrics([],q['relevance'],1)


def aggregate(rows):
    groups={}
    for lang in ['all','en','vi']:
        subset = [r for r in rows if lang=='all' or r['language']==lang]
        groups[lang] = {'queries':len(subset),'latency_ms':summary([r['latency_ms'] for r in subset]),
            **{metric:sum(r[metric] for r in subset)/len(subset) for metric in ['recall_at_k','precision_at_k','mrr_at_k','ndcg_at_k']}}
    return groups


def evaluate(store, corpus, *, config, mode, k, hops=2):
    rows=[]
    for query in corpus['queries']:
        started=time.perf_counter()
        result=store.search(query['query'],keys=query['keys'],scope=query['scope'],mode=mode,top_k=k,now=corpus['now'],hops=hops)
        elapsed=(time.perf_counter()-started)*1000
        ids=[hit['id'] for hit in result['hits']]
        valid = {d['id'] for d in corpus['documents'] if d.get('verified',True) and d['scope'] in {'*',query['scope']} and d['observed_at']<=corpus['now']<d['expires_at'] and d['id'] not in corpus['revoked']}
        if not set(ids)<=valid or any(m['id'] not in valid for m in result['direct_matches']):
            raise RuntimeError('scope/expiry/revocation evidence leakage')
        provenance_ids = [edge['evidence_id'] for h in result['hits'] for edge in h['graph_path']]
        if not set(provenance_ids)<=valid:
            raise RuntimeError('invalid graph provenance')
        if mode in {'semantic','hybrid','hybrid_graph'} and result['semantic_status'] != 'ready':
            raise RuntimeError('dense backend not ready: '+result['semantic_status'])
        rows.append({'query_id':query['id'],'language':query['language'],'config':config,'ids':ids,'latency_ms':elapsed,
            'semantic_status':result['semantic_status'],'graph_truncated':result['graph_truncated'],
            'graph_paths':{h['id']:h['graph_path'] for h in result['hits']},'version':result['version'],
            **ranking_metrics(ids,query['relevance'],k)})
    return {'mode':mode,'hops':hops,'summary':aggregate(rows),'rows':rows}


def run(args):
    lock=json.loads(args.lock.read_text())
    verify(lock,args.models)
    corpus=json.loads(args.manifest.read_text())
    validate_corpus(corpus)
    revision=lock['models']['e5']['revision']
    report={'milestone':'M36','status':'NOT_VERIFIED','environment':environment(),'model_revision':revision,
        'manifest_sha256':sha256(args.manifest),'lock_sha256':sha256(args.lock),'top_k':args.k,'threads':args.threads,'e5_max_sequence_length':256,'configs':{},
        'weight_bytes':sum(f['size'] for f in lock['models']['e5']['files'] if f['path'].endswith('.safetensors')),
        'limitations':['Small synthetic EN/VI smoke corpus with pending independent label review; no generalization claim.',
                       'No tuning or superiority claim. R3 vs R5 is graph on/off; hop and edge ablations reported separately.',
                       'Precision denominator is K, including empty retrieval slots. MRR is truncated at K; nDCG uses graded qrels.',
                       'RSS is sampled process-tree memory including Python; not exclusive model weight RAM.']}
    try:
        with PeakRSS() as ram, tempfile.TemporaryDirectory(prefix='mira-m36-') as directory:
            started=time.perf_counter()
            encoder=LocalE5(args.models/'e5',revision=revision,threads=args.threads)
            report['model_load_ms']=(time.perf_counter()-started)*1000
            vector=encoder.encode('synthetic qualification query',query=True)
            if len(vector)!=384 or abs(sum(v*v for v in vector)-1)>.01:
                raise RuntimeError('unexpected E5 dimension/normalization')
            report['embedding_dimension']=len(vector)
            store=KnowledgeStore(Path(directory)/'knowledge.db',embedder=encoder)
            try:
                started=time.perf_counter()
                for d in corpus['documents']:
                    store.ingest(Evidence(d['id'],d['scope'],d['text'],d['source'],d['observed_at'],d['expires_at'],d.get('verified',True)),exact_keys=d['exact_keys'],entities=d['entities'],edges=d['edges'])
                for eid in corpus['revoked']:
                    store.revoke(eid)
                report['index_ms']=(time.perf_counter()-started)*1000
                report['document_count']=len(corpus['documents'])
                report['query_count']=len(corpus['queries'])
                for config,mode in MODES.items():
                    report['configs'][config]=evaluate(store,corpus,config=config,mode=mode,k=args.k)
                for hops in [0,1]:
                    config=f'R5_hops_{hops}'
                    report['configs'][config]=evaluate(store,corpus,config=config,mode='hybrid_graph',k=args.k,hops=hops)
                with store.db:
                    store.db.execute('DELETE FROM edge')
                    store.db.execute('UPDATE revision SET version=version+1 WHERE id=1')
                report['configs']['R5_no_edges']=evaluate(store,corpus,config='R5_no_edges',mode='hybrid_graph',k=args.k)
                report['db_and_wal_bytes']=sum(p.stat().st_size for p in Path(directory).iterdir() if p.is_file())
            finally:
                store.close()
            report['peak_rss_bytes']=ram.peak
            report['rss_samples']=ram.samples
            baseline=report['configs']['R3']['summary']['all']
            graph=report['configs']['R5']['summary']['all']
            report['graph_delta_vs_hybrid']={m:graph[m]-baseline[m] for m in ['recall_at_k','precision_at_k','mrr_at_k','ndcg_at_k']}
            report['status']='MEASURED'
    except Exception as exc:
        report['error_type']=type(exc).__name__
        raise
    finally:
        write_report(args.output,report)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lock',type=Path,required=True)
    p.add_argument('--models',type=Path,required=True)
    p.add_argument('--manifest',type=Path,default=Path('benchmarks/retrieval_cases_v1.json'))
    p.add_argument('--k',type=int,default=5)
    p.add_argument('--threads',type=int,default=2)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    if args.output.exists():
        p.error("choose a new output path; refusing to overwrite prior evidence")
    if not 1<=args.k<=50 or not 1<=args.threads<=32:
        p.error('invalid budget')
    try:
        report=run(args)
    except Exception as exc:
        if not args.output.exists():
            write_report(args.output,{'milestone':'M36','status':'NOT_VERIFIED','error_type':type(exc).__name__,'live_metrics':None})
        raise
    print(json.dumps({'status':report['status'],'output':str(args.output)}))


if __name__=='__main__':
    main()
