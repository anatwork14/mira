"""Qualification-only local llama-server lifecycle; never used by protected flows."""
import errno
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, ProxyHandler
from mira.ai.classifier import NoRedirect


def wait_ready(endpoint, timeout=180):
    opener = build_opener(ProxyHandler({}), NoRedirect())
    started = time.perf_counter()
    while time.perf_counter()-started < timeout:
        try:
            with opener.open(endpoint+'/health',timeout=2) as response:
                if response.status == 200:
                    return (time.perf_counter()-started)*1000
        except HTTPError as exc:
            if exc.code != 503:
                raise
        except URLError as exc:
            # Only normal startup refusal/timeouts may be polled. Sandbox/DNS errors abort.
            reason = exc.reason
            if getattr(reason,'errno',None) not in {errno.ECONNREFUSED, errno.ETIMEDOUT} and not isinstance(reason,TimeoutError):
                raise
        time.sleep(.25)
    raise TimeoutError('llama-server readiness deadline exceeded')


class LocalRuntime:
    def __init__(self, *, model, native=None, compose=None, env_file=None, threads=4):
        if bool(native) == bool(compose):
            raise ValueError('select native executable or compose file')
        self.model, self.native, self.compose = Path(model), native, compose
        self.env_file, self.threads = env_file, threads
        self.process, self.started = None, False
        self.command = None
        self.load_ms = None
        self.identity = None
        self.ram_monitor = None

    def docker(self, *args):
        return subprocess.run(['docker',*args],capture_output=True,text=True,check=True).stdout.strip()

    def __enter__(self):
        started = time.perf_counter()
        # Refuse to interfere with a listener already bound to the qualification port.
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as port:
            port.bind(('127.0.0.1',8080))
        try:
            if self.native:
                self.identity = subprocess.run([self.native,'--version'],capture_output=True,text=True,check=True).stdout.strip()
                self.command = [self.native,'--model',str(self.model.resolve()),'--alias','Qwen3.5-0.8B','--host','127.0.0.1','--port','8080','--ctx-size','2048','--parallel','1','--threads',str(self.threads),'--n-gpu-layers','0','--jinja','--chat-template-kwargs','{"enable_thinking":false}','--no-cache-prompt','--cache-ram','0','--log-disable','--offline']
                self.process = subprocess.Popen(self.command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                self.started = True
                from benchmarks.live_common import PeakRSS
                self.ram_monitor = PeakRSS(self.process.pid)
                self.ram_monitor.__enter__()
            else:
                if not self.env_file:
                    raise ValueError('compose env file required')
                # Never replace an existing named service or container.
                existing = self.docker('ps','-a','--filter','name=^/mira-llm$','--format','{{.ID}}')
                if existing:
                    raise ValueError('mira-llm already exists; stop/remove it explicitly or use --existing')
                env = dict(line.split('=',1) for line in Path(self.env_file).read_text().splitlines() if line and not line.startswith('#'))
                image = env.get('MIRA_LLAMA_IMAGE','')
                import re
                if not re.fullmatch(r'ghcr.io/ggml-org/llama.cpp[^@]*@sha256:[0-9a-f]{64}',image):
                    raise ValueError('immutable llama.cpp image digest required')
                configured = Path(env['MIRA_MODELS_ROOT'])/'qwen'/env['MIRA_GGUF']
                if configured.resolve() != self.model.resolve():
                    raise ValueError('compose model differs from measured model')
                self.command = ['docker','compose','--env-file',str(Path(self.env_file).resolve()),'-f',str(Path(self.compose).resolve()),'up','-d','--pull','never']
                subprocess.run(self.command,check=True,capture_output=True,timeout=60,env={k:v for k,v in os.environ.items() if not k.startswith('MIRA_')})
                self.started = True
                self.identity = json.loads(self.docker('inspect','mira-llm'))[0]['Image']
            wait_ready('http://127.0.0.1:8080')
            if self.process and self.process.poll() is not None:
                raise RuntimeError('launched server exited; refuse measurements from another listener')
            self.load_ms = (time.perf_counter()-started)*1000
            return self
        except BaseException:
            self.__exit__(None,None,None)
            raise

    def container_peak(self):
        if self.compose and self.started:
            try:
                return int(self.docker('exec','mira-llm','cat','/sys/fs/cgroup/memory.peak'))
            except (subprocess.CalledProcessError,ValueError):
                return None
        return None

    def __exit__(self,*args):
        if self.ram_monitor:
            self.ram_monitor.__exit__(*args)
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        if self.compose and self.started:
            subprocess.run(['docker','stop','mira-llm'],check=False,capture_output=True)
        # Keep stopped container for owner inspection; never delete volumes or peer containers.
