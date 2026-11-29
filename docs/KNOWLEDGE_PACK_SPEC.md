# MIRA Standardized Knowledge Pack Specification (K02)

## Directory / Archive Layout

```text
knowledge-pack/
├── manifest.json
├── entities.jsonl
├── relationships.jsonl
├── evidence.jsonl
├── mitigations.jsonl
├── policies.json
├── checksums.json
└── signature
```

## Manifest Schema (`schema_version: 1`)

- `pack_id`, `version` (strict canonical SemVer), `schema_version`, `publisher`, `visibility` (`public` | `private` | `local-only`), `license`, `created_at` (ISO-8601), `expires_at` (ISO-8601), `dependencies` (`pack_id` or `pack_id@version`), `supported_entity_types`, `revoked`, `signature_alg` (`Ed25519`).

## Security & Separation Rules

- **Evidence vs. Policy:** `policies.json` recommendations are never auto-activated on import (`PackLifecycleRecord.policy_activated == False`).
- **Data Only:** Archives containing executables, symlinks, path traversal, or decompression-bomb streams are rejected before extraction.
- **Integrity:** `checksums.json` must cover every data file with SHA-256, and `signature` is an Ed25519 signature over canonical `checksums.json` verified against an explicitly trusted publisher key.
