# MIRA Private & Local-Only Knowledge Isolation

1. **Visibility Scopes:** Every pack declares `visibility` as `public`, `private`, or `local-only` (`PackVisibility`).
2. **Query Isolation:** `SecurePackManager.query_records(..., visibility_scope=PackVisibility.PUBLIC)` never returns `private` or `local-only` records, even when both share an `entity_id`.
3. **Public Pack Hygiene:** `PUBLIC` packs cannot contain `private`/`org-private`/`local-only` scoped evidence.
4. **Standard Exports:** `mira/interoperability/standards.py` strips whitespace, validates `PackVisibility`, and excludes `private` and `local-only` records from default public STIX 2.1 and JSONL exports.
5. **Repository Hygiene:** Internal company whitelists, inventories, private exposure findings, raw traffic, and signing keys must never be committed to the public repository.
