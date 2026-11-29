"""Self-contained entrypoint for packaged MIRA ONNX E5 Embedding sidecar (ND05)."""
from __future__ import annotations

import os
import uvicorn
from mira.embedding_service import create_embedding_app


def main() -> None:
    host = os.environ.get("EMBED_HOST", "127.0.0.1")
    port = int(os.environ.get("EMBED_PORT", "18090"))
    app = create_embedding_app()
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
