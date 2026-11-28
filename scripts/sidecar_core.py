"""Self-contained entrypoint for packaged MIRA Intelligence Core sidecar (ND02)."""
from __future__ import annotations

import os
import sys
from pathlib import Path
import uvicorn

# Ensure bundled knowledge/static assets are discoverable regardless of cwd
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    bundle_root = Path(sys._MEIPASS)
    os.environ.setdefault("MIRA_BUNDLE_ROOT", str(bundle_root))

from mira.runtime import create_live_dashboard_app


def main() -> None:
    default_data = Path.home() / ".mira" / "data"
    os.environ.setdefault("MIRA_TELEMETRY_DB", str(default_data / "telemetry.db"))
    os.environ.setdefault("MIRA_KNOWLEDGE_DB", str(default_data / "knowledge.db"))
    os.environ.setdefault("MIRA_GOVERNANCE_DB", str(default_data / "governance.db"))
    host = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
    port = int(os.environ.get("DASHBOARD_PORT", "8088"))
    app = create_live_dashboard_app()
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
