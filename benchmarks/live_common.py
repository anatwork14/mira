"""Deterministic metric and measured-resource utilities for live qualification."""
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import threading
import time


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1024*1024), b''):
            h.update(b)
    return h.hexdigest()


def summary(values):
    values = sorted(v for v in values if v is not None and math.isfinite(v))
    def percentile(q):
        if not values:
            return None
        index = (len(values)-1)*q
        low = int(index)
        return values[low] + (values[min(low+1,len(values)-1)]-values[low])*(index-low)
    return {'n': len(values), 'p50': percentile(.5), 'p95': percentile(.95), 'mean': sum(values)/len(values) if values else None}


def ranking_metrics(ids, relevance, k):
    if k < 1 or len(ids) != len(set(ids)) or not relevance or any(v <= 0 for v in relevance.values()):
        raise ValueError('unique rankings, positive qrels and k required')
    ranked = ids[:k]
    found = [relevance.get(i,0) for i in ranked]
    dcg = sum((2**grade-1)/math.log2(rank+2) for rank,grade in enumerate(found))
    ideal = sum((2**grade-1)/math.log2(rank+2) for rank,grade in enumerate(sorted(relevance.values(),reverse=True)[:k]))
    return {'recall_at_k': sum(v>0 for v in found)/len(relevance),
            'precision_at_k': sum(v>0 for v in found)/k,
            'mrr_at_k': next((1/(rank+1) for rank,v in enumerate(found) if v>0),0.),
            'ndcg_at_k': dcg/ideal}


def environment():
    packages = {}
    for name in ['pydantic','torch','sentence-transformers','transformers','numpy','psutil']:
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    revision = subprocess.run(['git','rev-parse','HEAD'],capture_output=True,text=True,check=True).stdout.strip()
    dirty = subprocess.run(['git','status','--porcelain'],capture_output=True,text=True,check=True).stdout.strip()
    return {'git_commit': revision, 'git_dirty': bool(dirty), 'platform': platform.platform(), 'machine':platform.machine(), 'python':sys.version, 'cpu_count':os.cpu_count(), 'packages':packages, 'source_sha256': {str(p):sha256(p) for folder in ['mira','benchmarks','scripts'] for p in sorted(Path(folder).rglob('*.py')) if '__pycache__' not in p.parts}}


class PeakRSS:
    """Sample process-tree RSS (50ms); a lower bound on peak, not GPU/container RAM."""
    def __init__(self, pid=None):
        import psutil
        self.psutil, self.pid = psutil, pid or os.getpid()
        self.peak, self.stop = 0, threading.Event()
        self.samples = 0
    def sample(self):
        try:
            process = self.psutil.Process(self.pid)
            processes = [process]+process.children(recursive=True)
            value = sum(p.memory_info().rss for p in processes if p.is_running())
            self.peak = max(self.peak,value)
            self.samples += 1
        except self.psutil.Error:
            pass
    def __enter__(self):
        self.sample()
        def run():
            while not self.stop.wait(.05):
                self.sample()
        self.thread = threading.Thread(target=run,daemon=True)
        self.thread.start()
        return self
    def __exit__(self,*args):
        self.sample()
        self.stop.set()
        self.thread.join()


def write_report(path, report):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    temp = path.with_suffix(path.suffix+'.partial')
    temp.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    temp.replace(path)
