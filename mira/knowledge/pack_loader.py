"""Secure Knowledge Pack Loader & Poisoning Defense (Phase 8 — K02, K03, K05).

Invariants:
- Supports K02 standard bundle format (manifest.json, entities.jsonl,
  relationships.jsonl, evidence.jsonl, mitigations.jsonl, policies.json,
  checksums.json, signature) AND signed zip/tar archives.
- Exact SHA-256 checksum coverage of ALL data files before signature acceptance.
- Streaming tar/zip extraction enforcing max_files and max_uncompressed_bytes
  before full enumeration/decompression.
- Strict SemVer precedence (2.0.0-rc.1 < 2.0.0) and same-version conflict rejection.
- Publisher & pack revocation immediately invalidates active records; v2 supersedes v1;
  queries filter expired records (expires_at <= now).
- K05 poisoning defense quarantines intra-pack & cross-pack conflicting claims and
  prompt-injection cues across all text fields.
- Strict Private vs Public isolation.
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
from dataclasses import dataclass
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

K02_DATA_FILES = frozenset(
    {"manifest.json", "entities.jsonl", "relationships.jsonl", "evidence.jsonl", "mitigations.jsonl", "policies.json"}
)
K02_ALL_FILES = K02_DATA_FILES | frozenset({"checksums.json", "signature"})
LEGACY_DATA_FILES = frozenset({"manifest.json", "records.jsonl"})
LEGACY_ALL_FILES = LEGACY_DATA_FILES | frozenset({"checksums.json", "signature.sig"})
_ALLOWED_FILES = K02_ALL_FILES | LEGACY_ALL_FILES

_SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$"
)


class PackSecurityError(ValueError):
    """Raised when a knowledge pack violates security, integrity, or lifecycle rules."""


def parse_semver(v: str) -> tuple[int, int, int, int, tuple[tuple[int, Any], ...]]:
    """Strict SemVer precedence where prereleases sort before releases (2.0.0-rc.1 < 2.0.0)."""
    m = _SEMVER_RE.fullmatch(v.strip())
    if not m:
        raise PackSecurityError(f"Invalid semantic version: {v!r}")
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    pre = m.group(4)
    if pre is None:
        return (major, minor, patch, 1, ())
    pre_parts: list[tuple[int, Any]] = []
    for part in pre.split("."):
        if part.isdigit():
            pre_parts.append((0, int(part)))
        else:
            pre_parts.append((1, part))
    return (major, minor, patch, 0, tuple(pre_parts))


def _parse_iso_ts(s: str) -> int:
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def _canonical_json(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def build_signed_pack_zip(
    *,
    manifest: KnowledgePackManifest,
    records: list[dict[str, Any]],
    private_key: Ed25519PrivateKey,
    extra_files: Optional[dict[str, bytes]] = None,
) -> bytes:
    """Helper to build a validly signed Ed25519 knowledge pack zip archive (K02-compatible)."""
    evidence_bytes = b"".join(_canonical_json(r) + b"\n" for r in records)
    manifest_bytes = _canonical_json(manifest.model_dump(mode="json"))
    data_files: dict[str, bytes] = {
        "manifest.json": manifest_bytes,
        "entities.jsonl": b"",
        "relationships.jsonl": b"",
        "evidence.jsonl": evidence_bytes,
        "mitigations.jsonl": b"",
        "policies.json": b"{}",
    }
    for name, content in (extra_files or {}).items():
        data_files[name] = content

    checksums = {k: hashlib.sha256(v).hexdigest() for k, v in sorted(data_files.items())}
    checksums_bytes = _canonical_json(checksums)
    sig_bytes = private_key.sign(checksums_bytes)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, content in data_files.items():
            zf.writestr(name, content)
        zf.writestr("checksums.json", checksums_bytes)
        zf.writestr("signature", sig_bytes)
    return buf.getvalue()


@dataclass
class QuarantinedRecord:
    """Suspicious, injection-bearing, or conflicting record held for review (K05)."""

    pack_id: str
    entity_id: str
    reason: str
    record: dict[str, Any]


def _extract_all_strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        out: list[str] = []
        for v in obj.values():
            out.extend(_extract_all_strings(v))
        return out
    if isinstance(obj, list):
        out = []
        for v in obj:
            out.extend(_extract_all_strings(v))
        return out
    return []


class SecurePackManager:
    """Ed25519-verified K02 knowledge pack loader with K05 poisoning & visibility isolation."""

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
        self._highest_versions: dict[str, tuple[int, int, int, int, tuple[tuple[int, Any], ...]]] = {}
        self._pack_digests: dict[tuple[str, Any], str] = {}
        self._pack_dependencies: dict[str, list[str]] = {}
        self._revoked_versions: set[tuple[str, str]] = set()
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
        """Revoke publisher and immediately remove all active records published by them."""
        self._revoked_publishers.add(publisher_id)
        for vis in self._active_records:
            self._active_records[vis] = [
                r for r in self._active_records[vis] if r.get("_publisher") != publisher_id
            ]
        for pid, rec in list(self._lifecycle.items()):
            if rec.publisher == publisher_id:
                self._lifecycle[pid] = rec.model_copy(
                    update={"status": PackStatus.REVOKED, "revoked_reason": "publisher_revoked"}
                )

    def revoke_pack(self, pack_id: str, version: str, reason: str = "revoked_by_operator") -> None:
        self._revoked_versions.add((pack_id, version))
        rec = self._lifecycle.get(pack_id)
        if rec is not None and rec.version == version:
            self._lifecycle[pack_id] = rec.model_copy(
                update={"status": PackStatus.REVOKED, "revoked_reason": reason}
            )
        for vis in self._active_records:
            self._active_records[vis] = [
                r
                for r in self._active_records[vis]
                if not (r.get("_pack_id") == pack_id and r.get("_version") == version)
            ]

    def _validate_member_path(self, name: str) -> None:
        if not name or name.startswith(("/", "\\")) or "\x00" in name:
            raise PackSecurityError(f"Unsafe absolute or null path: {name!r}")
        parts = Path(name).parts
        if ".." in parts:
            raise PackSecurityError(f"Path traversal forbidden: {name!r}")
        ext = Path(name).suffix.lower()
        if ext in _FORBIDDEN_EXTENSIONS:
            raise PackSecurityError(f"Executable file extension forbidden: {name!r}")
        if name not in _ALLOWED_FILES:
            raise PackSecurityError(f"Unexpected file in knowledge pack: {name!r}")

    def _validate_file_content(self, name: str, data: bytes) -> None:
        if name == "signature":
            return  # Raw 64-byte Ed25519 signature
        for magic in _EXECUTABLE_MAGICS:
            if data.startswith(magic):
                raise PackSecurityError(f"Executable magic bytes forbidden in {name!r}")

    def _safe_extract_archive(self, archive_bytes: bytes) -> dict[str, bytes]:
        if len(archive_bytes) > self.max_archive_bytes:
            raise PackSecurityError("Pack archive exceeds max_archive_bytes")

        files: dict[str, bytes] = {}
        total_uncompressed = 0
        file_count = 0

        if zipfile.is_zipfile(io.BytesIO(archive_bytes)):
            with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as zf:
                infos = zf.infolist()
                if len(infos) > self.max_files:
                    raise PackSecurityError("Pack exceeds max_files limit")
                for info in infos:
                    if info.is_dir():
                        continue
                    self._validate_member_path(info.filename)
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
            # P1 #1: Bound total decompressed TAR stream bytes BEFORE tarfile.open()
            import zlib

            if archive_bytes[:2] == b"\x1f\x8b":
                try:
                    decomp = zlib.decompressobj(16 + zlib.MAX_WBITS)
                    raw_tar = decomp.decompress(archive_bytes, self.max_uncompressed_bytes + 1)
                except zlib.error as exc:
                    raise PackSecurityError("Corrupt gzip tar archive") from exc
                if len(raw_tar) > self.max_uncompressed_bytes:
                    raise PackSecurityError("Decompression bomb / max_uncompressed_bytes exceeded")
            else:
                if len(archive_bytes) > self.max_uncompressed_bytes:
                    raise PackSecurityError("Decompression bomb / max_uncompressed_bytes exceeded")
                raw_tar = archive_bytes

            try:
                with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as tf:
                    for m in tf:
                        if m.isdir():
                            continue
                        file_count += 1
                        if file_count > self.max_files:
                            raise PackSecurityError("Pack exceeds max_files limit")
                        if m.issym() or m.islnk() or not m.isreg():
                            raise PackSecurityError(f"Unsafe tar member type: {m.name!r}")
                        self._validate_member_path(m.name)
                        if m.size > self.max_uncompressed_bytes - total_uncompressed:
                            raise PackSecurityError("Decompression bomb / max_uncompressed_bytes exceeded")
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

    def load_k02_bundle(
        self,
        bundle: dict[str, bytes],
        *,
        now: Optional[int] = None,
    ) -> PackLifecycleRecord:
        """Validate and load an in-memory K02 pack bundle dict directly."""
        if not isinstance(bundle, dict) or not bundle:
            raise PackSecurityError("Bundle must be a non-empty dict of filename -> bytes")
        total = 0
        for name, data in bundle.items():
            self._validate_member_path(name)
            if not isinstance(data, bytes):
                raise PackSecurityError(f"Pack member {name!r} must be bytes")
            total += len(data)
            if total > self.max_uncompressed_bytes:
                raise PackSecurityError("Decompression bomb / max_uncompressed_bytes exceeded")
            self._validate_file_content(name, data)
        return self._validate_and_activate(bundle, now=now)

    def load_pack(
        self,
        archive_bytes: bytes,
        *,
        now: Optional[int] = None,
    ) -> PackLifecycleRecord:
        """Extract, verify, screen for poisoning (K05), and activate a knowledge pack archive."""
        files = self._safe_extract_archive(archive_bytes)
        return self._validate_and_activate(files, now=now)

    def _validate_and_activate(
        self,
        files: dict[str, bytes],
        *,
        now: Optional[int] = None,
    ) -> PackLifecycleRecord:
        ts = int(time.time()) if now is None else int(now)

        is_k02 = set(files.keys()) == K02_ALL_FILES
        is_legacy = set(files.keys()) == LEGACY_ALL_FILES
        if not (is_k02 or is_legacy):
            raise PackSecurityError(f"Pack file set does not match K02 schema: {sorted(files.keys())}")

        expected_data_files = K02_DATA_FILES if is_k02 else LEGACY_DATA_FILES
        sig_file = "signature" if is_k02 else "signature.sig"
        records_file = "evidence.jsonl" if is_k02 else "records.jsonl"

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

        if manifest.publisher in self._revoked_publishers or manifest.publisher not in self._publishers:
            raise PackSecurityError(f"Untrusted or revoked publisher: {manifest.publisher!r}")

        # P1 #1: Require exact SHA-256 checksum coverage of ALL data files
        checksums = json.loads(files["checksums.json"].decode("utf-8"))
        if not isinstance(checksums, dict) or set(checksums.keys()) != expected_data_files:
            raise PackSecurityError("checksums.json must cover every data file exactly")
        for fname in expected_data_files:
            actual = hashlib.sha256(files[fname]).hexdigest()
            if actual != checksums[fname]:
                raise PackSecurityError(f"Checksum mismatch for {fname!r}")

        # Ed25519 signature verification
        try:
            raw_sig = files[sig_file]
            if is_k02:
                self._publishers[manifest.publisher].verify(raw_sig, files["checksums.json"])
            else:
                sig_bytes = base64.b64decode(raw_sig.strip())
                payload = _canonical_json({"manifest": manifest.model_dump(mode="json"), "checksums": checksums})
                self._publishers[manifest.publisher].verify(sig_bytes, payload)
        except (InvalidSignature, ValueError) as exc:
            raise PackSecurityError("Invalid Ed25519 pack signature") from exc

        # P1 #3 & #5: Strict canonical SemVer precedence + same-version conflict rejection
        ver_tuple = parse_semver(manifest.version)
        pack_digest = hashlib.sha256(files["checksums.json"]).hexdigest()
        prev_digest = self._pack_digests.get((manifest.pack_id, ver_tuple))
        if prev_digest is not None and prev_digest != pack_digest:
            raise PackSecurityError("Conflicting content at the same pack version")
        prev_high = self._highest_versions.get(manifest.pack_id)
        if prev_high is not None and ver_tuple < prev_high:
            raise PackSecurityError(
                f"Rollback rejected: {manifest.pack_id} {manifest.version} < active {prev_high}"
            )

        # P1 #2 & #7: Dependency version, active status, and non-expiry check
        for dep in manifest.dependencies:
            if "@" in dep:
                dep_id, dep_ver = dep.split("@", 1)
                dep_ver_tuple = parse_semver(dep_ver)
            else:
                dep_id, dep_ver_tuple = dep, None
            dep_rec = self._lifecycle.get(dep_id)
            if dep_rec is None or dep_rec.status != PackStatus.ACTIVE:
                raise PackSecurityError(f"Missing or inactive dependency: {dep!r}")
            if dep_rec.expires_at is not None and dep_rec.expires_at <= ts:
                raise PackSecurityError(f"Expired dependency: {dep!r}")
            if dep_ver_tuple is not None and parse_semver(dep_rec.version) != dep_ver_tuple:
                raise PackSecurityError(
                    f"Dependency version mismatch for {dep!r}: active is {dep_rec.version!r}"
                )

        # P1 #6: Parse K02 relationships (if present) to preserve entity <-> evidence bindings
        rel_entities_by_ev: dict[str, set[str]] = {}
        if is_k02 and files.get("relationships.jsonl"):
            for rln in files["relationships.jsonl"].decode("utf-8").splitlines():
                if not rln.strip():
                    continue
                rel = json.loads(rln)
                if not isinstance(rel, dict):
                    raise PackSecurityError("Relationship record must be a JSON object")
                ev_id = str(rel.get("evidence_id", ""))
                if ev_id:
                    s = rel_entities_by_ev.setdefault(ev_id, set())
                    for k in ("source", "target"):
                        if rel.get(k):
                            s.add(str(rel[k]))

        # P1 #4: Parse, validate, and screen ALL records BEFORE mutating active state (atomic swap)
        raw_lines = [ln for ln in files[records_file].decode("utf-8").splitlines() if ln.strip()]
        seen_claims: dict[str, set[str]] = {}
        for r in self._active_records[manifest.visibility]:
            if r.get("_pack_id") == manifest.pack_id:
                continue  # Will be superseded atomically below
            eid = str(r.get("entity_id", r.get("id", "")))
            claim = str(r.get("claim", ""))
            if eid and claim:
                seen_claims.setdefault(eid, set()).add(claim)

        accepted: list[dict[str, Any]] = []
        staged_quarantine: list[QuarantinedRecord] = []
        for ln in raw_lines:
            rec = json.loads(ln)
            if not isinstance(rec, dict):
                raise PackSecurityError("Pack record must be a JSON object")
            entity_id = str(rec.get("entity_id", rec.get("id", "")))
            all_text = " ".join(_extract_all_strings(rec))
            if detect_prompt_injection(all_text):
                staged_quarantine.append(
                    QuarantinedRecord(
                        pack_id=manifest.pack_id,
                        entity_id=entity_id,
                        reason="POISONING_PROMPT_INJECTION",
                        record=rec,
                    )
                )
                continue
            claim_val = str(rec.get("claim", ""))
            if entity_id and claim_val:
                if entity_id in seen_claims and claim_val not in seen_claims[entity_id]:
                    staged_quarantine.append(
                        QuarantinedRecord(
                            pack_id=manifest.pack_id,
                            entity_id=entity_id,
                            reason="POISONING_CONFLICTING_CLAIM",
                            record=rec,
                        )
                    )
                    continue
                seen_claims.setdefault(entity_id, set()).add(claim_val)

            # Collect all indexed entity IDs (entity_id, id, entities, source, target, relationships)
            indexed_ids: set[str] = set()
            for k in ("entity_id", "id", "source", "target"):
                if rec.get(k):
                    indexed_ids.add(str(rec[k]))
            if isinstance(rec.get("entities"), list):
                for e in rec["entities"]:
                    indexed_ids.add(str(e))
            if rec.get("id") and str(rec["id"]) in rel_entities_by_ev:
                indexed_ids.update(rel_entities_by_ev[str(rec["id"])])

            rec_obs = 0
            if isinstance(rec.get("observed_at"), int):
                rec_obs = int(rec["observed_at"])
                if rec_obs > ts:
                    raise PackSecurityError("Future-dated evidence record forbidden in pack")

            rec_exp = exp_ts
            if isinstance(rec.get("expires_at"), int):
                rec_exp = min(rec_exp, int(rec["expires_at"]))
                if rec_exp <= ts:
                    raise PackSecurityError("Expired evidence record forbidden in pack")

            if manifest.visibility == PackVisibility.PUBLIC:
                rec_scope = rec.get("scope")
                if rec_scope is not None and str(rec_scope).strip().lower() not in {"*", "public"}:
                    raise PackSecurityError(
                        f"Private or scoped evidence ({rec_scope!r}) forbidden in PUBLIC pack"
                    )

            rec_copy = dict(rec)
            rec_copy["_pack_id"] = manifest.pack_id
            rec_copy["_version"] = manifest.version
            rec_copy["_publisher"] = manifest.publisher
            rec_copy["_observed_at"] = rec_obs
            rec_copy["_expires_at"] = rec_exp
            rec_copy["_dependencies"] = list(manifest.dependencies)
            rec_copy["_visibility"] = manifest.visibility.value
            rec_copy["_indexed_entities"] = sorted(indexed_ids)
            accepted.append(rec_copy)

        # Atomic commit: supersede prior version records only after all validation succeeded
        for vis in self._active_records:
            self._active_records[vis] = [
                r for r in self._active_records[vis] if r.get("_pack_id") != manifest.pack_id
            ]
        self._active_records[manifest.visibility].extend(accepted)
        self.quarantine_queue.extend(staged_quarantine)
        self._highest_versions[manifest.pack_id] = ver_tuple
        self._pack_digests[(manifest.pack_id, ver_tuple)] = pack_digest
        self._pack_dependencies[manifest.pack_id] = list(manifest.dependencies)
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

    def _deps_valid(self, deps: list[str], ts: int, *, max_depth: int = 16) -> bool:
        """Validate bounded transitive dependency closure (active, unexpired, exact pinned version, cycle-safe)."""
        queue: list[tuple[str, int]] = [(d, 0) for d in deps]
        visited: set[str] = set()
        while queue:
            dep, depth = queue.pop(0)
            if depth > max_depth:
                return False
            if "@" in dep:
                dep_id, dep_ver = dep.split("@", 1)
                dep_ver_tuple = parse_semver(dep_ver)
            else:
                dep_id, dep_ver_tuple = dep, None
            dep_rec = self._lifecycle.get(dep_id)
            if dep_rec is None or dep_rec.status != PackStatus.ACTIVE:
                return False
            if dep_rec.expires_at is not None and dep_rec.expires_at <= ts:
                return False
            if dep_ver_tuple is not None and parse_semver(dep_rec.version) != dep_ver_tuple:
                return False
            if dep_id not in visited:
                visited.add(dep_id)
                for transitive in self._pack_dependencies.get(dep_id, ()):
                    queue.append((transitive, depth + 1))
        return True

    def query_records(
        self,
        entity_id: str,
        *,
        visibility_scope: PackVisibility = PackVisibility.PUBLIC,
        now: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        """Query active, unexpired records with strict visibility & dependency isolation."""
        ts = int(time.time()) if now is None else int(now)
        if visibility_scope == PackVisibility.PUBLIC:
            buckets = (PackVisibility.PUBLIC,)
        elif visibility_scope == PackVisibility.PRIVATE:
            buckets = (PackVisibility.PUBLIC, PackVisibility.PRIVATE)
        else:
            buckets = (PackVisibility.PUBLIC, PackVisibility.PRIVATE, PackVisibility.LOCAL_ONLY)

        out: list[dict[str, Any]] = []
        for b in buckets:
            for r in self._active_records[b]:
                if not (r.get("_observed_at", 0) <= ts < r.get("_expires_at", 0)):
                    continue
                if not self._deps_valid(r.get("_dependencies", []), ts):
                    continue
                indexed = r.get("_indexed_entities", [])
                if entity_id in indexed or r.get("entity_id", r.get("id")) == entity_id:
                    out.append(dict(r))
        return out
