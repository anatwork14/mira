"""Ed25519-Signed Policy Bundle Distribution & Activation (Phase 9 — Milestone E09).

Invariants:
- Ed25519 signature verification over canonical bundle metadata + content digest.
- Validates every nested policy matches bundle.tenant_id and bundle.org_id.
- Persists anti-rollback high-water marks in SQLite WAL (survives restart).
- get_active() re-verifies expiry, offline cap, issuer/key revocation, and
  signature at consumption time, returning a defensive deep copy.
"""
from __future__ import annotations

import base64
import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from mira.contracts import SignedPolicyBundle


class PolicyBundleError(ValueError):
    """Raised when a SignedPolicyBundle fails verification, scope, or anti-rollback checks."""


def _canonical_json(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _policies_digest(bundle: SignedPolicyBundle) -> str:
    raw = _canonical_json([p.model_dump(mode="json") for p in bundle.policies])
    return hashlib.sha256(raw).hexdigest()


def _signing_payload(bundle: SignedPolicyBundle) -> bytes:
    return _canonical_json(bundle.model_dump(mode="json", exclude={"signature"}))


class PolicyBundleManager:
    """Signs, verifies, and atomically activates Ed25519 SignedPolicyBundles with SQLite anti-rollback."""

    def __init__(self, *, offline_cap_seconds: int = 86400, db_path: str | Path = ":memory:") -> None:
        if offline_cap_seconds <= 0:
            raise ValueError("offline_cap_seconds must be positive")
        self.offline_cap_seconds = offline_cap_seconds
        self._lock = threading.RLock()
        self._issuer_keys: dict[tuple[str, str], Ed25519PublicKey] = {}
        self._revoked_issuers: set[str] = set()
        self._revoked_keys: set[tuple[str, str]] = set()
        self._active_bundles: dict[tuple[str, str], SignedPolicyBundle] = {}

        db_str = str(db_path)
        if db_str != ":memory:":
            Path(db_str).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_str, check_same_thread=False, timeout=5.0, isolation_level=None)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS policy_bundle_hwm (
                tenant_id TEXT NOT NULL,
                org_id TEXT NOT NULL,
                policy_version INTEGER NOT NULL,
                content_digest TEXT NOT NULL,
                PRIMARY KEY (tenant_id, org_id)
            )
            """
        )

    def register_issuer(self, issuer_id: str, key_id: str, public_key: Ed25519PublicKey) -> None:
        with self._lock:
            self._issuer_keys[(issuer_id, key_id)] = public_key
            self._revoked_issuers.discard(issuer_id)
            self._revoked_keys.discard((issuer_id, key_id))

    def revoke_issuer(self, issuer_id: str) -> None:
        with self._lock:
            self._revoked_issuers.add(issuer_id)

    def rotate_issuer_key(
        self,
        issuer_id: str,
        old_key_id: str,
        new_key_id: str,
        new_public_key: Ed25519PublicKey,
        *,
        revoke_old: bool = True,
    ) -> None:
        with self._lock:
            if revoke_old:
                self._revoked_keys.add((issuer_id, old_key_id))
            self._issuer_keys[(issuer_id, new_key_id)] = new_public_key

    @staticmethod
    def sign_bundle(bundle: SignedPolicyBundle, private_key: Ed25519PrivateKey) -> SignedPolicyBundle:
        digest = _policies_digest(bundle)
        prepared = bundle.model_copy(
            update={"content_digest_sha256": digest, "signature_alg": "Ed25519", "signature": ""}
        )
        sig = base64.b64encode(private_key.sign(_signing_payload(prepared))).decode("ascii")
        return prepared.model_copy(update={"signature": sig})

    def _verify_bundle_locked(
        self,
        bundle: SignedPolicyBundle,
        *,
        expected_org_id: str,
        expected_tenant_id: str,
        ts: int,
    ) -> None:
        if bundle.org_id != expected_org_id or bundle.tenant_id != expected_tenant_id:
            raise PolicyBundleError("Bundle org_id/tenant_id does not match target endpoint")
        for p in bundle.policies:
            if p.tenant_id != bundle.tenant_id or p.org_id != bundle.org_id:
                raise PolicyBundleError(
                    f"Nested policy {p.policy_id!r} org/tenant mismatch with bundle"
                )
        if bundle.revoked:
            raise PolicyBundleError("Bundle is marked revoked")
        if bundle.signature_alg != "Ed25519" or not bundle.signature:
            raise PolicyBundleError("Ed25519 signature required")
        if not (bundle.created_at <= ts < bundle.expires_at):
            raise PolicyBundleError("Bundle expired or not yet valid")
        if ts > bundle.created_at + self.offline_cap_seconds:
            raise PolicyBundleError("Bundle exceeds offline validity cap")
        if bundle.content_digest_sha256 != _policies_digest(bundle):
            raise PolicyBundleError("Bundle content_digest_sha256 mismatch")
        if bundle.issuer_id in self._revoked_issuers:
            raise PolicyBundleError(f"Issuer {bundle.issuer_id!r} is revoked")
        key_ref = (bundle.issuer_id, bundle.key_id)
        if key_ref in self._revoked_keys or key_ref not in self._issuer_keys:
            raise PolicyBundleError(f"Unknown or revoked issuer key: {key_ref}")
        try:
            sig_bytes = base64.b64decode(bundle.signature)
            self._issuer_keys[key_ref].verify(sig_bytes, _signing_payload(bundle))
        except (InvalidSignature, ValueError) as exc:
            raise PolicyBundleError("Invalid Ed25519 bundle signature") from exc

    def verify_and_activate(
        self,
        bundle: SignedPolicyBundle,
        *,
        expected_org_id: str,
        expected_tenant_id: str,
        now: Optional[int] = None,
    ) -> SignedPolicyBundle:
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            self._verify_bundle_locked(
                bundle, expected_org_id=expected_org_id, expected_tenant_id=expected_tenant_id, ts=ts
            )
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                row = self._conn.execute(
                    "SELECT policy_version, content_digest FROM policy_bundle_hwm WHERE tenant_id=? AND org_id=?",
                    (expected_tenant_id, expected_org_id),
                ).fetchone()
                if row is not None:
                    hwm_ver, hwm_dig = int(row[0]), str(row[1])
                    if bundle.policy_version < hwm_ver:
                        raise PolicyBundleError(f"Policy rollback rejected: {bundle.policy_version} < {hwm_ver}")
                    if bundle.policy_version == hwm_ver and bundle.content_digest_sha256 != hwm_dig:
                        raise PolicyBundleError("Conflicting bundle content at same policy_version")

                self._conn.execute(
                    "INSERT OR REPLACE INTO policy_bundle_hwm VALUES (?, ?, ?, ?)",
                    (expected_tenant_id, expected_org_id, bundle.policy_version, bundle.content_digest_sha256),
                )
                self._conn.execute("COMMIT")
            except Exception:
                if self._conn.in_transaction:
                    self._conn.execute("ROLLBACK")
                raise
            stored = bundle.model_copy(deep=True)
            self._active_bundles[(expected_tenant_id, expected_org_id)] = stored
            return stored.model_copy(deep=True)

    def get_active(
        self,
        tenant_id: str,
        org_id: str,
        *,
        now: Optional[int] = None,
    ) -> Optional[SignedPolicyBundle]:
        """Re-verify expiry, offline cap, issuer/key revocation, signature, and DB HWM at consumption time."""
        ts = int(time.time()) if now is None else int(now)
        with self._lock:
            active = self._active_bundles.get((tenant_id, org_id))
            if active is None:
                return None
            row = self._conn.execute(
                "SELECT policy_version, content_digest FROM policy_bundle_hwm WHERE tenant_id=? AND org_id=?",
                (tenant_id, org_id),
            ).fetchone()
            if row is not None:
                hwm_ver, hwm_dig = int(row[0]), str(row[1])
                if active.policy_version < hwm_ver or (
                    active.policy_version == hwm_ver and active.content_digest_sha256 != hwm_dig
                ):
                    return None
            try:
                self._verify_bundle_locked(active, expected_org_id=org_id, expected_tenant_id=tenant_id, ts=ts)
            except PolicyBundleError:
                return None
            return active.model_copy(deep=True)

    def close(self) -> None:
        with self._lock:
            self._conn.close()
