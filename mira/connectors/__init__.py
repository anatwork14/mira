"""Optional read-only endpoint inventory connectors (Phase 8.5 — H04)."""

from mira.connectors.macos_inventory import (
    MacOSInventoryConnector,
    SoftwareInventoryRecord,
)

__all__ = ["MacOSInventoryConnector", "SoftwareInventoryRecord"]
