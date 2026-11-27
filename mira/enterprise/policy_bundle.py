"""Ed25519-Signed Policy Bundle Distribution & Activation (Phase 9 — Milestone E09).

Invariants:
- Ed25519 signature verification over canonical bundle metadata + content digest.
- Enforces wrong-org / wrong-tenant rejection, revoked-issuer rejection,
  key rotation, anti-rollback (policy_version monotonic), and expiry + offline caps.
- Atomic activation per (tenant_id, org_id).
"""
from __future__ import annotations

import base64
import hashlib
import json
import threading
import time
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
    """Signs, verifies, and atomically activates Ed25519 SignedPolicyBundles."""

    def __init__(self, *, offline_cap_seconds: int = 86400) -> None:
        if offline_cap_seconds <= 0:
            raise ValueError("offline_cap_seconds must be positive")
        self.offline_cap_seconds = offline_cap_seconds
        self._lock = threading.RLock()
        # (issuer_id, key_id) -> Ed25519PublicKey
        self._issuer_keys: dict[tuple[str, str], Ed25519PublicKey] = {}
        self._revoked_issuers: set[str] = set()
        self._revoked_keys: set[tuple[str, str]] = set()
        self._active_bundles: dict[tuple[str, str], SignedPolicyBundle] = {}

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
    def sign_bundle(
        bundle: SignedPolicyBundle,
        private_key: Ed25519PrivateKey,
    ) -> SignedPolicyBundle:
        digest = _policies_digest(bundle)
        prepared = bundle.model_copy(
            update={"content_digest_sha256": digest, "signature_alg": "Ed25519", "signature": ""}
        )
        sig = base64.b64encode(private_key.sign(_signing_payload(prepared))).decode("ascii")
        return prepared.model_copy(update={"signature": sig})

    def verify_and_activate(
        self,
        bundle: SignedPolicyBundle,
        *,
        expected_org_id: str,
        expected_tenant_id: str,
        now: Optional[int] = None,
    ) -> SignedPolicyBundle:
        """Verify Ed25519 signature, org/tenant binding, expiry, offline cap, and anti-rollback."""
        ts = int(time.time()) if now is None else int(now)

        if bundle.org_id != expected_org_id or bundle.tenant_id != expected_tenant_id:
            raise PolicyBundleError("Bundle org_id/tenant_id does not match target endpoint")
        if bundle.revoked:
            raise PolicyBundleError("Bundle is marked revoked")
        if bundle.signature_alg != "Ed25519" or not bundle.signature:
            raise PolicyBundleError("Ed25519 signature required")
        if not (bundle.created_at <= ts < bundle.expires_at):
            raise PolicyBundleError("Bundle expired or not yet valid")
        if ts > bundle.created_at + self.offline_cap_seconds:
            raise PolicyBundleError("Bundle exceeds offline validity cap")

        expected_digest = _policies_digest(bundle)
        if bundle.content_digest_sha256 != expected_digest:
            raise PolicyBundleError("Bundle content_digest_sha256 mismatch")

        with self._lock:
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

            scope_key = (expected_tenant_id, expected_org_id)
            active = self._active_bundles.get(scope_key)
            if active is not None:
                if bundle.policy_version < active.policy_version:
                    raise PolicyBundleError(
                        f"Policy rollback rejected: {bundle.policy_version} < {active.policy_version}"
                    )
                if bundle.policy_version == active.policy_version and bundle.content_digest_sha256 != active.content_digest_sha256:
                    raise PolicyBundleError("Conflicting bundle content at same policy_version")

            self._active_bundles[scope_key] = bundle
            return bundle

    def get_active(self, tenant_id: str, org_id: str) -> Optional[SignedPolicyBundle]:
        with self._lock:
            return self._active_bundles.get((tenant_id, org_id))
