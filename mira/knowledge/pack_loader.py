"""Secure Knowledge Pack Loader & Poisoning Defense (Phase 8 — K03, K05).

Invariants:
- Ed25519 signature verification against an explicit trusted publisher registry.
- Strict archive safety: rejects path traversal, symlinks, decompression bombs,
  oversized packs, unexpected executable extensions/magic bytes.
- Strict lifecycle: rejects expired, revoked, missing-dependency, or rollback
  (older/revoked version) packs. Data only (`policy_activated=False`).
- K05 Poisoning Defense: quarantines injection-bearing or conflicting records.
- Strict Private vs Public isolation: shared entity IDs never leak private or
  local-only records into public queries/exports.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import tarfile
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from mira.contracts import (
    KnowledgePackManifest,
    PackLifecycleRecord,
    PackStatus,
    PackVisibility,
)
from mira.policy.engine import detect_prompt_injection

_FORBIDDEN_EXTENSIONS = frozenset(
    {
        ".py", ".pyc", ".sh", ".bash", ".zsh", ".exe", ".dll", ".so",
        ".dylib", ".bat", ".cmd", ".ps1", ".js", ".mjs", ".jar", ".bin",
    }
)
_EXECUTABLE_MAGICS = (b"#!/", b"\x7fELF", b"MZ", b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf")
_ALLOWED_DATA_FILES = frozenset({"manifest.json", "checksums.json", "signature.sig", "records.jsonl"})


class PackSecurityError(ValueError):
    """Raised when a knowledge pack violates security, integrity, or lifecycle rules."""


def _parse_semver(v: str) -> tuple[int, ...]:
    m = re.match(r"^v?(\d+(?:\.\d+)*)", v.strip())
    if not m:
        raise PackSecurityError(f"Invalid semantic version: {v!r}")
    return tuple(int(p) for p in m.group(1).split("."))


def _parse_iso_ts(s: str) -> int:
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def _canonical_sign_payload(manifest: KnowledgePackManifest, checksums: dict[str, str]) -> bytes:
    return json.dumps(
        {"manifest": manifest.model_dump(mode="json"), "checksums": checksums},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def build_signed_pack_zip(
    *,
    manifest: KnowledgePackManifest,
    records: list[dict[str, Any]],
    private_key: Ed25519PrivateKey,
    extra_files: Optional[dict[str, bytes]] = None,
) -> bytes:
    """Helper to build a validly signed Ed25519 knowledge pack zip archive."""
    records_bytes = "\n".join(json.dumps(r, sort_keys=True) for r in records).encode("utf-8")
    manifest_bytes = manifest.model_dump_json().encode("utf-8")
    checksums: dict[str, str] = {
        "manifest.json": hashlib.sha256(manifest_bytes).hexdigest(),
        "records.jsonl": hashlib.sha256(records_bytes).hexdigest(),
    }
    for name, content in (extra_files or {}).items():
        checksums[name] = hashlib.sha256(content).hexdigest()

    checksums_bytes = json.dumps(checksums, sort_keys=True).encode("utf-8")
    sig_bytes = private_key.sign(_canonical_sign_payload(manifest, checksums))
    sig_b64 = base64.b64encode(sig_bytes)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", manifest_bytes)
        zf.writestr("checksums.json", checksums_bytes)
        zf.writestr("signature.sig", sig_b64)
        zf.writestr("records.jsonl", records_bytes)
        for name, content in (extra_files or {}).items():
            zf.writestr(name, content)
    return buf.getvalue()


@dataclass
class QuarantinedRecord:
    """Suspicious, injection-bearing, or conflicting record held for review (K05)."""

    pack_id: str
    entity_id: str
    reason: str
    record: dict[str, Any]


class SecurePackManager:
    """Ed25519-verified knowledge pack loader with K05 poisoning & visibility isolation."""

    def __init__(
        self,
        *,
        max_archive_bytes: int = 4 * 1024 * 1024,
        max_uncompressed_bytes: int = 8 * 1024 * 1024,
        max_files: int = 32,
        allowed_schema_versions: frozenset[int] = frozenset({1}),
    ) -> None:
        self.max_archive_bytes = max_archive_bytes
        self.max_uncompressed_bytes = max_uncompressed_bytes
        self.max_files = max_files
        self.allowed_schema_versions = allowed_schema_versions

        self._publishers: dict[str, Ed25519PublicKey] = {}
        self._revoked_publishers: set[str] = set()
        self._lifecycle: dict[str, PackLifecycleRecord] = {}
        self._highest_versions: dict[str, tuple[int, ...]] = {}
        self._revoked_versions: set[tuple[str, str]] = set()
        # Active records stored per visibility bucket: never mixed on public queries
        self._active_records: dict[PackVisibility, list[dict[str, Any]]] = {
            PackVisibility.PUBLIC: [],
            PackVisibility.PRIVATE: [],
            PackVisibility.LOCAL_ONLY: [],
        }
        self.quarantine_queue: list[QuarantinedRecord] = []

    def register_publisher(self, publisher_id: str, public_key: Ed25519PublicKey) -> None:
        self._publishers[publisher_id] = public_key
        self._revoked_publishers.discard(publisher_id)

    def revoke_publisher(self, publisher_id: str) -> None:
        self._revoked_publishers.add(publisher_id)

    def revoke_pack(self, pack_id: str, version: str, reason: str = "revoked_by_operator") -> None:
        self._revoked_versions.add((pack_id, version))
        rec = self._lifecycle.get(pack_id)
        if rec is not None and rec.version == version:
            self._lifecycle[pack_id] = rec.model_copy(
                update={"status": PackStatus.REVOKED, "revoked_reason": reason}
            )
            # Remove revoked pack's records from active buckets
            for vis in self._active_records:
                self._active_records[vis] = [
                    r for r in self._active_records[vis] if r.get("_pack_id") != pack_id
                ]

    def _safe_extract_archive(self, archive_bytes: bytes) -> dict[str, bytes]:
        if len(archive_bytes) > self.max_archive_bytes:
            raise PackSecurityError("Pack archive exceeds max_archive_bytes")

        files: dict[str, bytes] = {}
        total_uncompressed = 0

        if zipfile.is_zipfile(io.BytesIO(archive_bytes)):
            with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as zf:
                infos = zf.infolist()
                if len(infos) > self.max_files:
                    raise PackSecurityError("Pack exceeds max_files limit")
                for info in infos:
                    if info.is_dir():
                        continue
                    self._validate_member_path(info.filename)
                    # Reject symlinks in zip external_attr
                    if (info.external_attr >> 16) & 0o170000 == 0o120000:
                        raise PackSecurityError(f"Symlink forbidden in pack: {info.filename!r}")
                    with zf.open(info, "r") as fp:
                        chunk = fp.read(self.max_uncompressed_bytes - total_uncompressed + 1)
                    total_uncompressed += len(chunk)
                    if total_uncompressed > self.max_uncompressed_bytes:
                        raise PackSecurityError("Decompression bomb / max_uncompressed_bytes exceeded")
                    self._validate_file_content(info.filename, chunk)
                    files[info.filename] = chunk
        else:
            try:
                with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:*") as tf:
                    members = tf.getmembers()
                    if len(members) > self.max_files:
                        raise PackSecurityError("Pack exceeds max_files limit")
                    for m in members:
                        if m.isdir():
                            continue
                        if m.issym() or m.islnk() or not m.isreg():
                            raise PackSecurityError(f"Unsafe tar member type: {m.name!r}")
                        self._validate_member_path(m.name)
                        fp = tf.extractfile(m)
                        if fp is None:
                            continue
                        chunk = fp.read(self.max_uncompressed_bytes - total_uncompressed + 1)
                        total_uncompressed += len(chunk)
                        if total_uncompressed > self.max_uncompressed_bytes:
                            raise PackSecurityError("Decompression bomb / max_uncompressed_bytes exceeded")
                        self._validate_file_content(m.name, chunk)
                        files[m.name] = chunk
            except tarfile.TarError as exc:
                raise PackSecurityError("Unsupported or corrupt pack archive") from exc

        return files

    def _validate_member_path(self, name: str) -> None:
        if not name or name.startswith(("/", "\\")) or "\x00" in name:
            raise PackSecurityError(f"Unsafe absolute or null path: {name!r}")
        parts = Path(name).parts
        if ".." in parts:
            raise PackSecurityError(f"Path traversal forbidden: {name!r}")
        ext = Path(name).suffix.lower()
        if ext in _FORBIDDEN_EXTENSIONS:
            raise PackSecurityError(f"Executable file extension forbidden: {name!r}")
        if name not in _ALLOWED_DATA_FILES:
            raise PackSecurityError(f"Unexpected file in knowledge pack: {name!r}")

    def _validate_file_content(self, name: str, data: bytes) -> None:
        for magic in _EXECUTABLE_MAGICS:
            if data.startswith(magic):
                raise PackSecurityError(f"Executable magic bytes forbidden in {name!r}")

    def load_pack(
        self,
        archive_bytes: bytes,
        *,
        now: Optional[int] = None,
    ) -> PackLifecycleRecord:
        """Verify, stage, screen for poisoning (K05), and activate a knowledge pack."""
        ts = int(time.time()) if now is None else int(now)
        files = self._safe_extract_archive(archive_bytes)

        for req in ("manifest.json", "checksums.json", "signature.sig", "records.jsonl"):
            if req not in files:
                raise PackSecurityError(f"Missing required pack file: {req}")

        manifest = KnowledgePackManifest.model_validate_json(files["manifest.json"])
        if manifest.schema_version not in self.allowed_schema_versions:
            raise PackSecurityError(f"Unsupported schema_version: {manifest.schema_version}")
        if manifest.signature_alg != "Ed25519":
            raise PackSecurityError(f"Unsupported signature_alg: {manifest.signature_alg}")
        if not manifest.license.strip():
            raise PackSecurityError("Pack license is required")
        if manifest.revoked or (manifest.pack_id, manifest.version) in self._revoked_versions:
            raise PackSecurityError("Pack is revoked")

        exp_ts = _parse_iso_ts(manifest.expires_at)
        if exp_ts <= ts:
            raise PackSecurityError("Pack is expired")

        # Publisher trust check
        if manifest.publisher in self._revoked_publishers or manifest.publisher not in self._publishers:
            raise PackSecurityError(f"Untrusted or revoked publisher: {manifest.publisher!r}")

        # Checksum verification
        checksums = json.loads(files["checksums.json"].decode("utf-8"))
        for fname, expected_hash in checksums.items():
            if fname not in files:
                raise PackSecurityError(f"Checksum references missing file: {fname!r}")
            actual = hashlib.sha256(files[fname]).hexdigest()
            if actual != expected_hash:
                raise PackSecurityError(f"Checksum mismatch for {fname!r}")

        # Ed25519 signature verification
        try:
            sig_bytes = base64.b64decode(files["signature.sig"].strip())
            self._publishers[manifest.publisher].verify(
                sig_bytes, _canonical_sign_payload(manifest, checksums)
            )
        except (InvalidSignature, ValueError) as exc:
            raise PackSecurityError("Invalid Ed25519 pack signature") from exc

        # Rollback prevention
        ver_tuple = _parse_semver(manifest.version)
        prev_high = self._highest_versions.get(manifest.pack_id)
        if prev_high is not None and ver_tuple < prev_high:
            raise PackSecurityError(
                f"Rollback rejected: {manifest.pack_id} {manifest.version} < active {prev_high}"
            )

        # Dependency check
        for dep in manifest.dependencies:
            dep_rec = self._lifecycle.get(dep)
            if dep_rec is None or dep_rec.status != PackStatus.ACTIVE:
                raise PackSecurityError(f"Missing or inactive dependency: {dep!r}")

        # K05 Poisoning defense: screen records before activation
        raw_lines = [ln for ln in files["records.jsonl"].decode("utf-8").splitlines() if ln.strip()]
        existing_claims: dict[str, set[str]] = {}
        for r in self._active_records[manifest.visibility]:
            eid = str(r.get("entity_id", ""))
            claim = str(r.get("claim", ""))
            if eid and claim:
                existing_claims.setdefault(eid, set()).add(claim)

        accepted: list[dict[str, Any]] = []
        for ln in raw_lines:
            rec = json.loads(ln)
            text = str(rec.get("fact", "")) + " " + str(rec.get("claim", ""))
            entity_id = str(rec.get("entity_id", ""))
            if detect_prompt_injection(text):
                self.quarantine_queue.append(
                    QuarantinedRecord(
                        pack_id=manifest.pack_id,
                        entity_id=entity_id,
                        reason="POISONING_PROMPT_INJECTION",
                        record=rec,
                    )
                )
                continue
            claim_val = str(rec.get("claim", ""))
            if entity_id and claim_val and entity_id in existing_claims and claim_val not in existing_claims[entity_id]:
                self.quarantine_queue.append(
                    QuarantinedRecord(
                        pack_id=manifest.pack_id,
                        entity_id=entity_id,
                        reason="POISONING_CONFLICTING_CLAIM",
                        record=rec,
                    )
                )
                continue
            rec_copy = dict(rec)
            rec_copy["_pack_id"] = manifest.pack_id
            rec_copy["_visibility"] = manifest.visibility.value
            accepted.append(rec_copy)

        self._active_records[manifest.visibility].extend(accepted)
        self._highest_versions[manifest.pack_id] = ver_tuple
        lifecycle = PackLifecycleRecord(
            pack_id=manifest.pack_id,
            version=manifest.version,
            publisher=manifest.publisher,
            visibility=manifest.visibility,
            status=PackStatus.ACTIVE,
            signature_verified=True,
            activated_at=ts,
            expires_at=exp_ts,
            policy_activated=False,
        )
        self._lifecycle[manifest.pack_id] = lifecycle
        return lifecycle

    def query_records(
        self,
        entity_id: str,
        *,
        visibility_scope: PackVisibility = PackVisibility.PUBLIC,
    ) -> list[dict[str, Any]]:
        """Query active records with strict visibility isolation.

        PUBLIC queries NEVER return PRIVATE or LOCAL_ONLY records even on shared entity_id.
        """
        if visibility_scope == PackVisibility.PUBLIC:
            buckets = (PackVisibility.PUBLIC,)
        elif visibility_scope == PackVisibility.PRIVATE:
            buckets = (PackVisibility.PUBLIC, PackVisibility.PRIVATE)
        else:
            buckets = (PackVisibility.PUBLIC, PackVisibility.PRIVATE, PackVisibility.LOCAL_ONLY)

        out: list[dict[str, Any]] = []
        for b in buckets:
            for r in self._active_records[b]:
                if r.get("entity_id") == entity_id:
                    out.append(dict(r))
        return out
