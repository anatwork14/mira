"""Optional Read-Only macOS & Local Endpoint Inventory Connector (Phase 8.5 — H04).

Privacy & Safety Invariants:
- Strictly read-only metadata collection (importlib.metadata + Info.plist only).
- NEVER executes packages, NEVER scans arbitrary user files, clipboard,
  Keychain/passwords, or browser history.
- Explicitly distinguishes: whitelisted, downloaded, installed, running,
  network_observed.
"""
from __future__ import annotations

import importlib.metadata
import platform
import plistlib
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

ObservationState = Literal[
    "whitelisted",
    "downloaded",
    "installed",
    "running",
    "network_observed",
]

_FORBIDDEN_PATH_SEGMENTS = frozenset(
    {
        "Documents",
        "Desktop",
        "Downloads",
        "Keychains",
        "Safari",
        "Chrome",
        "Firefox",
        ".ssh",
        ".aws",
        ".gnupg",
    }
)


@dataclass(frozen=True)
class SoftwareInventoryRecord:
    """Structured read-only software inventory record."""

    name: str
    version: str
    publisher: str
    os: str
    ecosystem: str
    purl: str
    install_source: str
    state: ObservationState
    timestamp: int


class MacOSInventoryConnector:
    """Read-only connector collecting safe Python and macOS .app bundle metadata."""

    def __init__(self, *, allowed_app_dirs: Optional[tuple[Path, ...]] = None) -> None:
        self._allowed_app_dirs = allowed_app_dirs

    def collect_python_packages(
        self,
        *,
        limit: int = 500,
        now: Optional[int] = None,
    ) -> list[SoftwareInventoryRecord]:
        """Read installed Python distribution metadata via importlib.metadata (no execution)."""
        ts = int(time.time()) if now is None else int(now)
        os_name = platform.system().lower() or "macos"
        records: list[SoftwareInventoryRecord] = []
        for dist in importlib.metadata.distributions():
            if len(records) >= limit:
                break
            meta = dist.metadata
            name = (meta.get("Name") or "").strip()
            version = (dist.version or "UNKNOWN").strip()
            if not name:
                continue
            publisher = (meta.get("Author") or meta.get("Maintainer") or "UNKNOWN").strip()
            records.append(
                SoftwareInventoryRecord(
                    name=name,
                    version=version,
                    publisher=publisher,
                    os=os_name,
                    ecosystem="pypi",
                    purl=f"pkg:pypi/{name.lower()}@{version}",
                    install_source="python-env",
                    state="installed",
                    timestamp=ts,
                )
            )
        return records

    def collect_macos_applications(
        self,
        apps_dir: str | Path = "/Applications",
        *,
        limit: int = 500,
        now: Optional[int] = None,
    ) -> list[SoftwareInventoryRecord]:
        """Read Info.plist metadata from *.app bundles in an approved applications directory."""
        ts = int(time.time()) if now is None else int(now)
        root = Path(apps_dir).resolve()

        # Refuse scanning sensitive user directories
        if any(part in _FORBIDDEN_PATH_SEGMENTS for part in root.parts):
            raise ValueError(f"Refusing to scan sensitive user directory: {root}")
        if self._allowed_app_dirs is not None:
            allowed = {p.resolve() for p in self._allowed_app_dirs}
            if root not in allowed:
                raise ValueError(f"Directory {root} is not in allowed_app_dirs")
        if not root.is_dir():
            return []

        records: list[SoftwareInventoryRecord] = []
        for entry in sorted(root.iterdir()):
            if len(records) >= limit:
                break
            if entry.is_symlink() or not entry.is_dir() or not entry.name.endswith(".app"):
                continue
            contents_dir = entry / "Contents"
            plist_path = contents_dir / "Info.plist"
            if contents_dir.is_symlink() or plist_path.is_symlink() or not plist_path.is_file():
                continue
            plist_real = plist_path.resolve()
            if not plist_real.is_relative_to(root) or any(
                part in _FORBIDDEN_PATH_SEGMENTS for part in plist_real.parts
            ):
                continue
            try:
                with plist_path.open("rb") as fp:
                    info = plistlib.load(fp)
            except Exception:
                continue
            name = str(info.get("CFBundleName") or info.get("CFBundleDisplayName") or entry.stem).strip()
            version = str(info.get("CFBundleShortVersionString") or info.get("CFBundleVersion") or "UNKNOWN").strip()
            bundle_id = str(info.get("CFBundleIdentifier") or name.lower()).strip()
            publisher = bundle_id.split(".")[1] if bundle_id.count(".") >= 2 else "UNKNOWN"
            records.append(
                SoftwareInventoryRecord(
                    name=name,
                    version=version,
                    publisher=publisher,
                    os="macos",
                    ecosystem="macos-app",
                    purl=f"pkg:macos/{bundle_id}@{version}",
                    install_source=str(root),
                    state="installed",
                    timestamp=ts,
                )
            )
        return records
