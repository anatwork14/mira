"""Optional local multilingual dense encoder & internal service client. No downloads during runtime."""
from __future__ import annotations

import json
import math
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional


class LocalE5:
    def __init__(self, model_path, *, revision, threads=2):
        if not Path(model_path).is_dir() or not revision:
            raise ValueError("provide pre-downloaded model directory and pinned revision")
        import torch

        torch.set_num_threads(threads)
        self.model_id = "multilingual-e5-small@" + revision
        self._torch = torch
        try:
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(
                str(model_path), device="cpu", local_files_only=True, trust_remote_code=False
            )
            self.model.max_seq_length = 256
            self._backend = "sentence_transformers"
        except ImportError:
            from transformers import AutoModel, AutoTokenizer

            self._tokenizer = AutoTokenizer.from_pretrained(
                str(model_path), local_files_only=True
            )
            self._hf_model = AutoModel.from_pretrained(
                str(model_path), local_files_only=True
            )
            self._hf_model.eval()
            self._backend = "transformers"

    def encode(self, text, *, query):
        prefix = "query: " if query else "passage: "
        full = prefix + text
        if self._backend == "sentence_transformers":
            return self.model.encode(full, normalize_embeddings=True, show_progress_bar=False).tolist()
        torch = self._torch
        encoded = self._tokenizer(
            full, max_length=256, padding=True, truncation=True, return_tensors="pt"
        )
        with torch.no_grad():
            out = self._hf_model(**encoded)
            mask = encoded["attention_mask"].unsqueeze(-1).expand(out.last_hidden_state.size()).float()
            pooled = (out.last_hidden_state * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)
            normed = torch.nn.functional.normalize(pooled, p=2, dim=1)
        return normed[0].cpu().tolist()


class OnnxE5:
    """ONNX Runtime CPU encoder for multilingual-e5-small (no PyTorch dependency)."""

    def __init__(
        self,
        tokenizer_path: str | Path,
        onnx_model_path: str | Path,
        *,
        revision: str,
        threads: int = 2,
    ) -> None:
        tok_file = Path(tokenizer_path)
        if tok_file.is_dir():
            tok_file = tok_file / "tokenizer.json"
        model_file = Path(onnx_model_path)
        if not tok_file.is_file() or not model_file.is_file() or not revision:
            raise ValueError("provide pre-downloaded tokenizer.json, ONNX model file, and pinned revision")

        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self._np = np
        self.model_id = "multilingual-e5-small@" + revision
        self._backend = "onnx_int8" if "int8" in model_file.name.lower() else "onnx_fp32"
        self._tokenizer = Tokenizer.from_file(str(tok_file))
        self._tokenizer.enable_truncation(max_length=256)
        self._tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        opts.inter_op_num_threads = 1
        self._session = ort.InferenceSession(str(model_file), sess_options=opts, providers=["CPUExecutionProvider"])
        self._input_names = {inp.name for inp in self._session.get_inputs()}

    def encode_batch(self, texts: list[str], *, query: bool) -> list[list[float]]:
        np = self._np
        prefix = "query: " if query else "passage: "
        fulls = [prefix + t for t in texts]
        encoded = self._tokenizer.encode_batch(fulls)
        input_ids = np.array([e.ids for e in encoded], dtype=np.int64)
        attention_mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
        feeds = {"input_ids": input_ids, "attention_mask": attention_mask}
        if "token_type_ids" in self._input_names:
            feeds["token_type_ids"] = np.zeros_like(input_ids, dtype=np.int64)
        last_hidden = self._session.run(["last_hidden_state"], feeds)[0]
        mask = attention_mask[:, :, None].astype(np.float32)
        pooled = (last_hidden * mask).sum(axis=1) / np.clip(mask.sum(axis=1), 1e-9, None)
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        normed = pooled / np.clip(norms, 1e-12, None)
        return normed.tolist()

    def encode(self, text: str, *, query: bool) -> list[float]:
        return self.encode_batch([text], query=query)[0]


class RemoteE5:
    """Bounded HTTP client for internal MIRA embedding service (no untrusted external calls)."""

    def __init__(
        self,
        endpoint: str,
        *,
        revision: str,
        timeout: float = 3.0,
        allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost", "mira-embedding"),
    ) -> None:
        from urllib.parse import urlsplit

        parsed = urlsplit(endpoint)
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in {"http", "https"} or host not in allowed_hosts:
            raise ValueError(f"disallowed embedding endpoint host: {host}")
        self.endpoint = endpoint.rstrip("/")
        self.revision = revision
        self.model_id = "multilingual-e5-small@" + revision
        self.timeout = timeout
        self._backend = "remote_e5"

    def health(self) -> Optional[dict]:
        try:
            with urllib.request.urlopen(f"{self.endpoint}/health", timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self._backend = str(data.get("backend", "remote_e5"))
                return data
        except Exception:
            return None

    def encode(self, text: str, *, query: bool) -> list[float]:
        if len(text) > 2048:
            text = text[:2048]
        payload = json.dumps({"texts": [text], "query": bool(query)}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.endpoint}/embed",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("model_revision") != self.revision:
            raise RuntimeError("embedding service model_revision mismatch")
        vecs = data.get("embeddings") or []
        if not vecs or len(vecs[0]) != 384 or not all(math.isfinite(x) for x in vecs[0]):
            raise RuntimeError("invalid embedding response")
        return [float(x) for x in vecs[0]]
