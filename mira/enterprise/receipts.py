"""Ed25519-Signed, SHA-256 Hash-Linked Verifiable Security Receipt Ledger (Phase 9 — E10).

Invariants:
- Zero credentials, cookies, Authorization headers, or raw payloads ever stored.
- Every receipt is SHA-256 hash-linked (`prev_receipt_hash` -> `receipt_hash`)
  and Ed25519-signed.
- Supports independent `verify_receipt()` and `verify_chain()` tamper detection.
"""
from __future__ import annotations

import base64
import hashlib
import json
import threading
from typing import Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from mira.contracts import VerifiableSecurityReceipt
from mira.storage.telemetry import _validate_privacy_safe

GENESIS_HASH = "0" * 64


class ReceiptVerificationError(ValueError):
    """Raised when a receipt or receipt chain fails integrity/signature verification."""


def _compute_receipt_hash(receipt: VerifiableSecurityReceipt) -> str:
    payload = json.dumps(
        receipt.model_dump(mode="json", exclude={"receipt_hash", "signature"}),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class ReceiptLedger:
    """In-memory / exportable Ed25519-signed hash-chained receipt ledger per tenant."""

    def __init__(
        self,
        *,
        private_key: Optional[Ed25519PrivateKey] = None,
        key_id: str = "rcpt-k1",
    ) -> None:
        self._priv = private_key or Ed25519PrivateKey.generate()
        self._pub = self._priv.public_key()
        self.key_id = key_id
        self._keys: dict[str, Ed25519PublicKey] = {key_id: self._pub}
        self._lock = threading.RLock()
        self._chains: dict[tuple[str, str], list[VerifiableSecurityReceipt]] = {}

    def register_public_key(self, key_id: str, public_key: Ed25519PublicKey) -> None:
        with self._lock:
            self._keys[key_id] = public_key

    def issue_receipt(self, receipt: VerifiableSecurityReceipt) -> VerifiableSecurityReceipt:
        """Privacy-validate, hash-link, Ed25519-sign, and append a VerifiableSecurityReceipt."""
        _validate_privacy_safe(receipt.model_dump(mode="json"))
        scope_key = (receipt.tenant_id, receipt.org_id)
        with self._lock:
            chain = self._chains.setdefault(scope_key, [])
            prev_hash = chain[-1].receipt_hash if chain else GENESIS_HASH
            linked = receipt.model_copy(
                update={
                    "prev_receipt_hash": prev_hash,
                    "key_id": self.key_id,
                    "signature_alg": "Ed25519",
                    "receipt_hash": "",
                    "signature": "",
                }
            )
            rhash = _compute_receipt_hash(linked)
            sig = base64.b64encode(self._priv.sign(rhash.encode("ascii"))).decode("ascii")
            signed = linked.model_copy(update={"receipt_hash": rhash, "signature": sig})
            chain.append(signed)
            return signed

    def verify_receipt(self, receipt: VerifiableSecurityReceipt) -> bool:
        """Verify receipt_hash and Ed25519 signature."""
        if receipt.signature_alg != "Ed25519" or not receipt.signature or not receipt.receipt_hash:
            return False
        expected_hash = _compute_receipt_hash(receipt)
        if receipt.receipt_hash != expected_hash:
            return False
        with self._lock:
            pub = self._keys.get(receipt.key_id)
        if pub is None:
            return False
        try:
            pub.verify(base64.b64decode(receipt.signature), receipt.receipt_hash.encode("ascii"))
            return True
        except (InvalidSignature, ValueError):
            return False

    def verify_chain(self, tenant_id: str, org_id: str) -> bool:
        """Verify every receipt and contiguous prev_receipt_hash link for (tenant_id, org_id)."""
        with self._lock:
            chain = list(self._chains.get((tenant_id, org_id), ()))
        expected_prev = GENESIS_HASH
        for rcpt in chain:
            if rcpt.tenant_id != tenant_id or rcpt.org_id != org_id:
                return False
            if rcpt.prev_receipt_hash != expected_prev:
                return False
            if not self.verify_receipt(rcpt):
                return False
            expected_prev = rcpt.receipt_hash
        return True

    def get_chain(self, tenant_id: str, org_id: str) -> list[VerifiableSecurityReceipt]:
        with self._lock:
            return list(self._chains.get((tenant_id, org_id), ()))
