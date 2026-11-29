"""Run MIRA Intelligence Hub dashboard via mira.runtime:create_live_dashboard_app."""
from __future__ import annotations

import os
import uvicorn

from mira.runtime import create_live_dashboard_app


def main() -> None:
    app = create_live_dashboard_app(
        telemetry_db_path=os.environ.get("MIRA_TELEMETRY_DB", "/var/lib/mira/telemetry.db"),
        knowledge_db_path=os.environ.get("MIRA_KNOWLEDGE_DB", "/var/lib/mira/knowledge.db"),
        e5_model_path=os.environ.get("MIRA_E5_MODEL_PATH"),
        e5_revision=os.environ.get("MIRA_E5_REVISION", "614241f622f53c4eeff9890bdc4f31cfecc418b3"),
        llm_endpoint=os.environ.get("MIRA_LLM_ENDPOINT", "http://mira-llm:8080"),
        model_version=os.environ.get("MIRA_MODEL_VERSION", "Qwen3.5-0.8B-Q4_0"),
    )
    host = os.environ.get("DASHBOARD_HOST", "0.0.0.0")
    port = int(os.environ.get("DASHBOARD_PORT", "8088"))
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
