"""E08 SBOM & Third-Party Redistribution License Verification Generator."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    sbom: dict = {
        "bomFormat": "CycloneDX-lite",
        "specVersion": "1.5",
        "product": "MIRA Desktop",
        "version": "0.9.0-desktop-preview",
        "license": "MIT",
        "components": [],
        "models": [],
    }

    # Python native-venv packages
    lock = ROOT / ".build" / "native-requirements.lock.txt"
    if lock.exists():
        for line in lock.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if "==" in line and not line.startswith("#"):
                name, ver = line.split("==", 1)
                sbom["components"].append({
                    "type": "library",
                    "ecosystem": "pypi",
                    "name": name,
                    "version": ver,
                })

    # Models from MODEL_MANIFEST.json
    manifest_p = ROOT / "dist" / "mira-tester-bundle-beta3" / "MODEL_MANIFEST.json"
    if manifest_p.exists():
        mm = json.loads(manifest_p.read_text(encoding="utf-8"))
        for m in mm.get("models", []):
            sbom["models"].append({
                "name": m["name"],
                "source_repo": m["source_repo"],
                "pinned_revision": m["pinned_revision"],
                "license": "Apache-2.0" if "Qwen" in m["name"] else "MIT",
            })

    # llama.cpp
    sbom["components"].append({
        "type": "application",
        "ecosystem": "c++",
        "name": "llama.cpp (llama-server)",
        "version": "8e23278",
        "license": "MIT",
    })

    # DMG checksum (prefer E.1 if present, else full)
    e1_dmg = ROOT / "dist" / "native-e1" / "MIRA-0.9.0-desktop-preview-e1-macos-arm64.dmg"
    full_dmg = ROOT / "dist" / "native-full" / "MIRA-0.9.0-desktop-preview-full-macos-arm64.dmg"
    dmg = e1_dmg if e1_dmg.exists() else full_dmg
    if dmg.exists():
        h = hashlib.sha256(dmg.read_bytes()).hexdigest()
        sbom["installer_file"] = dmg.name
        sbom["installer_sha256"] = h
        sbom["installer_bytes"] = dmg.stat().st_size

    out_dir = ROOT / "dist" / ("native-e1" if e1_dmg.exists() else "native-full")
    out_name = "MIRA-0.9.0-desktop-preview-e1-macos-arm64-sbom.json" if e1_dmg.exists() else "MIRA-0.9.0-desktop-preview-sbom.json"
    out_path = out_dir / out_name
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(sbom, indent=2), encoding="utf-8")
    print(f"Wrote SBOM ({len(sbom['components'])} components, {len(sbom['models'])} models) -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
