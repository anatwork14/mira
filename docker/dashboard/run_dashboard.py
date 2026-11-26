"""Run MIRA Intelligence Hub dashboard reading live SQLite WAL telemetry."""
from __future__ import annotations

import os
import uvicorn

from mira.contracts import ResourceMetrics
from mira.dashboard.app import DashboardState, create_app
from mira.storage.telemetry import TelemetryStore


def main() -> None:
    db_path = os.environ.get("MIRA_TELEMETRY_DB", "/var/lib/mira/telemetry.db")
    store = TelemetryStore(db_path)
    state = DashboardState(
        get_metrics=lambda: store.latest_metrics() or ResourceMetrics(),
        get_events=lambda limit=100: store.list_events(limit=limit),
    )
    app = create_app(state)
    host = os.environ.get("DASHBOARD_HOST", "0.0.0.0")
    port = int(os.environ.get("DASHBOARD_PORT", "8088"))
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
