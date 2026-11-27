# MIRA Verifiable Security Receipts

`mira/enterprise/receipts.py` (`ReceiptLedger`) issues Ed25519-signed, SHA-256 hash-linked `VerifiableSecurityReceipt` records scoped by `(tenant_id, org_id)`:

- **Privacy:** Rejects credentials, auth tokens, and raw traffic payloads before signing.
- **Verification:** `verify_receipt()` validates the canonical hash and Ed25519 signature; `verify_chain()` verifies sequential `prev_receipt_hash` linkage.
- **Trust Boundary:** Local hash chaining detects internal record modification, but cannot by itself prevent an attacker with full local disk write access from truncating tail entries without external signed checkpointing.
