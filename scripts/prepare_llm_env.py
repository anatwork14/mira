#!/usr/bin/env python3
"""Write a quantization-specific compose env using an already-pulled immutable image."""
import argparse
import json
from pathlib import Path
import subprocess
from download_models import verify


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lock',type=Path,required=True)
    p.add_argument('--models',type=Path,required=True)
    p.add_argument('--image',default='ghcr.io/ggml-org/llama.cpp:server')
    p.add_argument('--quantization',choices=['Q4_K_M','Q8_0'],required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    lock=json.loads(args.lock.read_text())
    verify(lock,args.models)
    if args.output.exists():
        p.error('choose a new env file; refusing overwrite')
    image=json.loads(subprocess.run(['docker','image','inspect',args.image],check=True,capture_output=True,text=True).stdout)[0]
    digests=[d for d in image.get('RepoDigests',[]) if d.startswith('ghcr.io/ggml-org/llama.cpp@sha256:')]
    if len(digests)!=1:
        raise ValueError('expected official image repository digest; pull image explicitly first')
    files=[f['path'] for f in lock['models']['qwen']['files'] if args.quantization.lower() in f['path'].lower()]
    if len(files)!=1:
        raise ValueError('expected unique verified quantization')
    fields={'MIRA_LLAMA_IMAGE':digests[0],'MIRA_MODELS_ROOT':str(args.models.resolve()),'MIRA_GGUF':files[0],'MIRA_THREADS':'4'}
    if any(any(c in value for c in '\n\r$#\"\'') for value in fields.values()):
        raise ValueError('unsupported env path characters')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(''.join(f'{key}={value}\n' for key,value in fields.items()))
    print(json.dumps({'env':str(args.output),'image_digest':digests[0],'platform':image.get('Architecture')}))


if __name__=='__main__':
    main()
