"""M35: actual bounded Qwen HTTP classification; no mock or rules-only fallback.
Run python -m benchmarks.qualify_qwen --help. Only synthetic input is accepted.
"""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import time
from urllib.error import URLError
from mira.ai.classifier import SecurityClassifier
from mira.ai.runtime import LocalRuntime, wait_ready
from mira.contracts import SecurityObservation, TrafficFeatures, Direction
from benchmarks.live_common import PeakRSS, environment, sha256, summary, write_report
from scripts.download_models import verify


def observation(text):
    return SecurityObservation(flow_id='qualification-synthetic',direction=Direction.REQUEST,
        features=TrafficFeatures(flow_id='qualification-synthetic',direction=Direction.REQUEST,http_method='POST',scheme='https',canonical_host='fixture.example',port=443,canonical_origin='https://fixture.example',sanitized_excerpt=text))


def run(args):
    lock = json.loads(args.lock.read_text())
    verify(lock,args.models)
    quant = args.quantization
    files = [f for f in lock['models']['qwen']['files'] if quant.lower() in f['path'].lower()]
    if len(files) != 1:
        raise ValueError('quantization must match exactly one verified weight file')
    weight = args.models/'qwen'/files[0]['path']
    manifest = json.loads(args.manifest.read_text())
    if manifest.get('synthetic') is not True or not manifest['cases']:
        raise ValueError('frozen synthetic cases required')
    report = {'milestone':'M35','status':'NOT_VERIFIED','environment':environment(),'quantization':quant,
        'weight_bytes':weight.stat().st_size,'weight_sha256':sha256(weight),'model_revision':lock['models']['qwen']['revision'],
        'manifest_sha256':sha256(args.manifest),'lock_sha256':sha256(args.lock),'samples':[],
        'server_load_to_ready_ms':None,'server_peak_ram_bytes':None,'peak_ram_method':None,
        'limitations':['Synthetic wiring corpus, not a held-out security accuracy benchmark.','No production enforcement claims.','Load-to-ready includes process/container creation and readiness polling; not uncached disk load.']}
    runtime = None if args.existing else LocalRuntime(model=weight,native=args.native_server,compose=args.compose,env_file=args.env_file,threads=args.threads)
    try:
        with runtime if runtime else nullcontext(None) as server:
            if server is None:
                wait_ready('http://127.0.0.1:8080',timeout=3)
            else:
                report['server_load_to_ready_ms'] = server.load_ms
                report['runtime_identity'] = server.identity
                report['runtime_command'] = server.command
            pid = server.process.pid if server and server.process else args.server_pid
            # Client RSS is always labeled separately from server/container memory.
            with PeakRSS() as client_ram, PeakRSS(pid) if pid else nullcontext(None) as server_ram:
                client = SecurityClassifier(timeout=args.timeout)
                base = client._post
                for repeat in range(args.repeats):
                    for case in manifest['cases']:
                        capture = {}
                        def measured(payload):
                            payload['cache_prompt'] = False
                            payload['seed'] = 0
                            try:
                                raw = base(payload)
                            except Exception as exc:
                                capture['error_type'] = type(exc).__name__
                                if isinstance(exc,(PermissionError,URLError)):
                                    capture['transport_abort'] = True
                                raise
                            capture['timings'] = {k:v for k,v in raw.get('timings',{}).items() if k in {'prompt_n','prompt_ms','predicted_n','predicted_ms','cache_n'} and type(v) in {int,float} and v>=0}
                            capture['finish_reason'] = raw.get('choices',[{}])[0].get('finish_reason')
                            return raw
                        client.transport = measured
                        now = int(time.time())
                        evidence = {'hits':[dict(id='fixture-evidence',scope='*',text=case['evidence'],source='synthetic-m35-v1',observed_at=now-1,expires_at=now+3600)]}
                        result = client.classify(observation(case['text']),evidence,now=now)
                        sample = {'case_id':case['id'],'language':case['language'],'repeat':repeat,'phase':'cold_first_request' if not report['samples'] else 'warm',
                            'e2e_ms':result.latency_ms,'schema_and_citation_valid':result.valid_schema,'assessment':result.assessment.value,
                            'expected_assessment':case['expected'],'label_correct':result.assessment.value==case['expected'],**capture}
                        report['samples'].append(sample)
                        if capture.get('transport_abort'):
                            raise RuntimeError('transport blocked/unavailable; stopped without retry')
                report['client_peak_rss_bytes'] = client_ram.peak
                if server_ram:
                    report['server_peak_ram_bytes'] = max(server_ram.peak,server.ram_monitor.peak if server and server.ram_monitor else 0)
                    report['peak_ram_method'] = '50ms sampled server process-tree RSS; lower bound, excludes GPU'
                elif server:
                    report['server_peak_ram_bytes'] = server.container_peak()
                    report['peak_ram_method'] = 'Linux cgroup memory.peak; includes container file cache, not process RSS'
            samples = report['samples']
            report['structured_json_success_rate'] = sum(s['schema_and_citation_valid'] for s in samples)/len(samples)
            report['label_accuracy_synthetic'] = sum(s['label_correct'] for s in samples)/len(samples)
            report['latency_ms'] = {name: summary([s.get('timings',{}).get(key) if key else s['e2e_ms'] for s in samples]) for name,key in [('prefill','prompt_ms'),('decode','predicted_ms'),('e2e',None)]}
            report['warm_e2e_ms'] = summary([s['e2e_ms'] for s in samples if s['phase']=='warm'])
            report['missing_timing_samples'] = sum(not {'prompt_ms','predicted_ms'} <= set(s.get('timings',{})) for s in samples)
            report['measurement_gaps'] = []
            if report['server_load_to_ready_ms'] is None:
                report['measurement_gaps'].append('server_load_to_ready_ms')
            if report['server_peak_ram_bytes'] is None:
                report['measurement_gaps'].append('server_peak_ram_bytes')
            if report['missing_timing_samples']:
                report['measurement_gaps'].append('server_prefill_decode_timings')
            report['status'] = ('FAILED_STRUCTURED_OUTPUT' if not all(s['schema_and_citation_valid'] for s in samples)
                                else 'PARTIAL_MEASUREMENTS' if report['measurement_gaps'] else 'MEASURED')
    except Exception as exc:
        report['error_type'] = type(exc).__name__
        report['error'] = 'Live run incomplete; inspect host runtime separately. No raw response retained.'
        raise
    finally:
        write_report(args.output,report)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lock',type=Path,required=True)
    p.add_argument('--models',type=Path,required=True)
    p.add_argument('--quantization',choices=['Q4_K_M','Q8_0'],required=True)
    launch = p.add_mutually_exclusive_group(required=True)
    launch.add_argument('--native-server')
    launch.add_argument('--compose',type=Path)
    launch.add_argument('--existing',action='store_true',help='External runtime: startup remains null; caller verifies server model identity')
    p.add_argument('--env-file',type=Path)
    p.add_argument('--server-pid',type=int)
    p.add_argument('--threads',type=int,default=4)
    p.add_argument('--timeout',type=float,default=60)
    p.add_argument('--repeats',type=int,default=3)
    p.add_argument('--manifest',type=Path,default=Path('benchmarks/qwen_cases_v1.json'))
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    if args.output.exists():
        p.error("choose a new output path; refusing to overwrite prior evidence")
    if args.repeats<1 or not 1<=args.threads<=32 or not 0<args.timeout<=60:
        p.error('invalid run budget')
    try:
        report=run(args)
    except Exception as exc:
        if not args.output.exists():
            write_report(args.output,{'milestone':'M35','status':'NOT_VERIFIED','error_type':type(exc).__name__,'live_metrics':None})
        raise
    print(json.dumps({'status':report['status'],'output':str(args.output)}))
    raise SystemExit(0 if report['status']=='MEASURED' else 1)


if __name__ == '__main__':
    main()
