"""Deterministic, data-only Ed25519 packs; publisher keys are pinned by the caller.

Validation stages data only. Imported policies never become enforcement rules.
No archive extraction, executable files, embedded signing keys, or network I/O.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from mira.contracts import KnowledgePackManifest, PackLifecycleRecord, PackVisibility
from mira.retrieval import RELATIONS, normalize_key


DATA_FILES = ("entities.jsonl", "relationships.jsonl", "evidence.jsonl", "mitigations.jsonl", "policies.json")
FILES = frozenset((*DATA_FILES, "manifest.json", "checksums.json", "signature"))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("duplicate JSON key")
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("non-finite JSON")))


def epoch(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timezone required")
    return int(dt.timestamp())


def contains_policy(value):
    if isinstance(value, dict):
        return any(k in {'policies', 'policy_activated', 'rules', 'decision', 'actions'} or contains_policy(v)
                   for k, v in value.items())
    return isinstance(value, list) and any(contains_policy(v) for v in value)


def manifest_check(manifest, now):
    if (not manifest.pack_id or not manifest.version or not manifest.publisher or not manifest.license
            or manifest.schema_version != 1 or manifest.signature_alg != "Ed25519"
            or manifest.revoked or len(set(manifest.dependencies)) != len(manifest.dependencies)
            or any(not d or "@" not in d for d in manifest.dependencies)):
        raise ValueError("invalid/revoked manifest")
    created, expires = epoch(manifest.created_at), epoch(manifest.expires_at)
    if not created <= now < expires:
        raise ValueError("pack expired or not yet valid")
    return expires


@dataclass(frozen=True)
class ValidatedPack:
    manifest: KnowledgePackManifest
    entities: tuple
    relationships: tuple
    evidence: tuple
    mitigations: tuple
    policies: dict
    lifecycle: PackLifecycleRecord


class KnowledgePackBuilder:
    def build(self, manifest, *, private_key, entities=(), relationships=(), evidence=(),
              mitigations=(), policies=None):
        m = KnowledgePackManifest.model_validate(manifest)
        evidence = tuple(evidence)
        if not isinstance(private_key, Ed25519PrivateKey):
            raise ValueError("Ed25519 private key required")
        bundle = {"manifest.json": canonical(m.model_dump(mode="json"))}
        for name, rows in zip(DATA_FILES[:4], (entities, relationships, evidence, mitigations)):
            bundle[name] = b"".join(canonical(row) + b"\n" for row in rows)
        bundle["policies.json"] = canonical(policies if policies is not None else {})
        bundle["checksums.json"] = canonical({k: hashlib.sha256(v).hexdigest() for k, v in sorted(bundle.items())})
        bundle["signature"] = private_key.sign(bundle["checksums.json"])
        # Builder and validator enforce the same schema; creation time is sufficient here.
        KnowledgePackValidator({m.publisher: private_key.public_key()}).validate(
            bundle, now=epoch(m.created_at), scope=(evidence[0].get('scope', '') if evidence and m.visibility != PackVisibility.PUBLIC else 'private-build'), local=True,
            dependencies=m.dependencies)
        return bundle


class KnowledgePackValidator:
    def __init__(self, trusted_publishers, *, max_bytes=16 * 1024 * 1024, max_records=20000):
        self.trusted_publishers = dict(trusted_publishers)
        self.max_bytes, self.max_records = max_bytes, max_records

    def validate(self, bundle, *, now, scope="public", local=False, dependencies=(), revocations=()):
        if not isinstance(bundle, dict) or set(bundle) != FILES:
            raise ValueError("unexpected/missing pack files")
        if any(not isinstance(v, bytes) for v in bundle.values()) or sum(map(len, bundle.values())) > self.max_bytes:
            raise ValueError("pack size/type budget exceeded")
        sums = parse(bundle["checksums.json"])
        expected = {k: hashlib.sha256(v).hexdigest() for k, v in bundle.items() if k not in {"checksums.json", "signature"}}
        if sums != expected or canonical(sums) != bundle["checksums.json"]:
            raise ValueError("checksum mismatch")
        m = KnowledgePackManifest.model_validate(parse(bundle["manifest.json"]))
        key = self.trusted_publishers.get(m.publisher)
        if isinstance(key, bytes):
            key = Ed25519PublicKey.from_public_bytes(key)
        if not isinstance(key, Ed25519PublicKey):
            raise ValueError("untrusted publisher")
        try:
            key.verify(bundle["signature"], bundle["checksums.json"])
        except InvalidSignature as exc:
            raise ValueError("invalid signature") from exc
        expires = manifest_check(m, now)
        if m.pack_id in revocations or f"{m.pack_id}@{m.version}" in revocations:
            raise ValueError("revoked pack")
        if (not set(m.dependencies).issubset(set(dependencies)) or f"{m.pack_id}@{m.version}" in m.dependencies
                or any(d in revocations or d.rsplit('@', 1)[0] in revocations for d in m.dependencies)):
            raise ValueError("unavailable/cyclic dependency")
        if m.visibility != PackVisibility.PUBLIC and scope in {"", "*", "public"}:
            raise ValueError("private pack requires concrete private scope")
        if m.visibility == PackVisibility.LOCAL_ONLY and not local:
            raise ValueError("local-only pack cannot cross host boundary")
        rows = []
        for name in DATA_FILES[:4]:
            items = tuple(parse(line) for line in bundle[name].splitlines() if line.strip())
            if len(items) > self.max_records or any(not isinstance(i, dict) or not isinstance(i.get("id"), str) or not i["id"] for i in items):
                raise ValueError("invalid/oversized records")
            if len({i["id"] for i in items}) != len(items):
                raise ValueError("duplicate record ID")
            rows.append(items)
        entities, relationships, evidence, mitigations = rows
        if sum(map(len, rows)) > self.max_records:
            raise ValueError("record budget exceeded")
        entity_ids = {normalize_key(i["id"]) for i in entities}
        if len(entity_ids) != len(entities):
            raise ValueError("duplicate canonical entity")
        evidence_ids = {i["id"] for i in evidence}
        for item in evidence:
            if (not isinstance(item.get("source"), str) or not item["source"]
                    or type(item.get("observed_at")) is not int or type(item.get("expires_at")) is not int
                    or not 0 <= item["observed_at"] <= now < item["expires_at"] <= expires
                    or type(item.get("verified")) is not bool
                    or contains_policy(item)):
                raise ValueError("invalid evidence provenance/policy separation")
            if m.visibility == PackVisibility.PUBLIC and item.get("scope", "*") != "*":
                raise ValueError("private evidence in public pack")
            if m.visibility != PackVisibility.PUBLIC and item.get("scope") != scope:
                raise ValueError("evidence scope mismatch")
        for item in relationships:
            if (item.get("relation") not in RELATIONS or item.get("evidence_id") not in evidence_ids
                    or normalize_key(item["source"]) not in entity_ids or normalize_key(item["target"]) not in entity_ids):
                raise ValueError("unbacked relationship")
        policies = parse(bundle["policies.json"])
        if not isinstance(policies, dict):
            raise ValueError("policies must be a separate object")
        lifecycle = PackLifecycleRecord(pack_id=m.pack_id, version=m.version, publisher=m.publisher,
                                        visibility=m.visibility, signature_verified=True, expires_at=expires)
        return ValidatedPack(m, entities, relationships, evidence, mitigations, policies, lifecycle)

    def import_pack(self, bundle, **kwargs):
        """Return a STAGED record only; no policy/store activation occurs."""
        return self.validate(bundle, **kwargs)

    def read_directory(self, directory):
        root = Path(directory)
        if root.is_symlink() or not root.is_dir() or {p.name for p in root.iterdir()} != FILES:
            raise ValueError("invalid pack directory")
        result = {}
        total = 0
        for name in sorted(FILES):
            path = root / name
            if path.is_symlink() or not path.is_file():
                raise ValueError("regular pack files required")
            with path.open("rb") as stream:
                data = stream.read(self.max_bytes - total + 1)
            total += len(data)
            if total > self.max_bytes:
                raise ValueError("pack size exceeded")
            result[name] = data
        return result
