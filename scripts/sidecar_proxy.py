"""Self-contained entrypoint for packaged MIRA Native mitmproxy sidecar (ND03)."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from mitmproxy.tools.main import mitmdump

# Ensure PyInstaller bundles MIRA proxy addon dependencies into PYZ
import mira.ai.classifier  # noqa: F401
import mira.ai.intent  # noqa: F401
import mira.ai.sequences  # noqa: F401
import mira.contracts  # noqa: F401
import mira.enterprise.catalog  # noqa: F401
import mira.knowledge.live_bootstrap  # noqa: F401


def main() -> None:
    if len(sys.argv) > 1:
        mitmdump(sys.argv[1:])
        return
    default_data = Path.home() / ".mira" / "data"
    os.environ.setdefault("MIRA_TELEMETRY_DB", str(default_data / "telemetry.db"))
    os.environ.setdefault("MIRA_KNOWLEDGE_DB", str(default_data / "knowledge.db"))
    os.environ.setdefault("MIRA_OBSERVATION_GRAPH_DB", str(default_data / "observation_graph.db"))
    os.environ.setdefault("MIRA_AGENT_AUTH_DB", str(default_data / "agent_auth.db"))
    os.environ.setdefault("MIRA_TASK_MANIFEST_DB", str(default_data / "task_manifest.db"))
    os.environ.setdefault("MIRA_BUDGETS_DB", str(default_data / "budgets.db"))
    listen_host = os.environ.get("MIRA_PROXY_HOST", "127.0.0.1")
    listen_port = os.environ.get("MIRA_PROXY_PORT", "18080")
    confdir = os.environ.get("MIRA_PROXY_CONFDIR", str(Path.home() / ".mira" / "mitm"))
    Path(confdir).mkdir(parents=True, exist_ok=True)
    addon_path = os.environ.get("MIRA_PROXY_ADDON")
    if not addon_path and getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        addon_path = str(Path(sys._MEIPASS) / "docker" / "proxy" / "mitm_entry.py")
    args = [
        "--listen-host", listen_host,
        "--listen-port", listen_port,
        "--set", f"confdir={confdir}",
    ]
    if addon_path and Path(addon_path).exists():
        args.extend(["-s", addon_path])
    mitmdump(args)


if __name__ == "__main__":
    main()
