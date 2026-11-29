"""Internal-only bounded E5 Embedding Service (P0 E3).

- Single loaded model instance (ONNX FP32/INT8 or PyTorch LocalE5).
- No public host port; internal network only.
- Bounded input length, bounded batch size, bounded concurrency queue, request timeout.
- No raw traffic persistence; no unauthorized external network requests.
"""
from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from mira.embedding import LocalE5, OnnxE5

MAX_TEXT_CHARS = 2048
MAX_BATCH_SIZE = 32
MAX_CONCURRENT_REQUESTS = 4
REQUEST_TIMEOUT_SECONDS = 5.0


class EmbedRequest(BaseModel):
    texts: List[str] = Field(..., min_length=1, max_length=MAX_BATCH_SIZE)
    query: bool = True


def create_embedding_app(
    *,
    model_path: str | None = None,
    onnx_path: str | None = None,
    revision: str = "614241f622f53c4eeff9890bdc4f31cfecc418b3",
    threads: int = 2,
) -> FastAPI:
    m_dir = model_path or os.environ.get("MIRA_E5_MODEL_PATH", "/models/multilingual-e5-small")
    o_file = onnx_path or os.environ.get("MIRA_E5_ONNX_PATH", "/models/multilingual-e5-small-onnx/model.onnx")
    rev = os.environ.get("MIRA_E5_REVISION", revision)

    if o_file and Path(o_file).is_file():
        encoder = OnnxE5(m_dir, o_file, revision=rev, threads=threads)
    else:
        encoder = LocalE5(m_dir, revision=rev, threads=threads)

    sem = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
    app = FastAPI(title="MIRA Internal E5 Embedding Service", docs_url=None, redoc_url=None)

    @app.get("/health")
    def health() -> dict:
        return {
            "status": "ok",
            "model_id": encoder.model_id,
            "model_revision": rev,
            "backend": encoder._backend,
            "dim": 384,
            "max_text_chars": MAX_TEXT_CHARS,
            "max_batch_size": MAX_BATCH_SIZE,
        }

    @app.post("/embed")
    async def embed(req: EmbedRequest) -> dict:
        for t in req.texts:
            if len(t) > MAX_TEXT_CHARS:
                raise HTTPException(status_code=400, detail=f"text exceeds {MAX_TEXT_CHARS} chars")
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT_SECONDS):
                async with sem:
                    t0 = time.perf_counter()
                    if hasattr(encoder, "encode_batch"):
                        vecs = await asyncio.to_thread(encoder.encode_batch, req.texts, query=req.query)
                    else:
                        vecs = await asyncio.to_thread(
                            lambda: [encoder.encode(t, query=req.query) for t in req.texts]
                        )
                    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        except TimeoutError:
            raise HTTPException(status_code=504, detail="embedding request timed out")
        return {
            "model_id": encoder.model_id,
            "model_revision": rev,
            "backend": encoder._backend,
            "dim": 384,
            "embeddings": vecs,
            "latency_ms": latency_ms,
        }

    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        create_embedding_app(),
        host=os.environ.get("EMBED_HOST", "0.0.0.0"),
        port=int(os.environ.get("EMBED_PORT", "8090")),
        log_level="warning",
    )
