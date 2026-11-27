# MIRA — Final Knowledge Inventory Report (F03)

## 1. Operational Container Database (`/var/lib/mira/knowledge.db` in `mira-proxy`)
- **Knowledge Revision:** `5`
- **Evidence Records:** `5` (seeded from `mira.knowledge.ingestor:synthetic_fixtures`)
- **Revoked Evidence:** `0`
- **Dense Embeddings in `mitm_entry.py`:** `0` (`mitm_entry.py` constructs `KnowledgeStore` without `LocalE5`)

## 2. Reviewed Library Catalog (`mira/enterprise/catalog.py:ReviewedSoftwareCatalog`)
- **Software Products:** `130` across `13` categories (`browsers`, `dev-tools`, `runtimes`, `ides`, `databases`, `db-clients`, `package-managers`, `productivity`, `communication`, `ai-apps`, `ai-apis`, `remote-access`, `os-utilities`)
- **Publishers:** `106`
- **Reviewed Official Download URLs:** `7` (`123` products explicitly marked missing source coverage — never fabricated)
- **Guidance Evidence Cards:** `32` (`16` English, `16` Vietnamese)
- **Graph Relationships:** `137`
- **Embeddings:** `0` with default constructor; `32` guidance-only embeddings when initialized with `LocalE5` (`0` embeddings on exact facts or relationships).

## 3. Feed Adapters vs. Operational Ingestion
- **Implemented Adapters:** OSV, CISA KEV, NVD, CVE JSON, EPSS (`mira/knowledge/feeds.py`, `sources.py`, `updater.py`, `sbom.py`).
- **Operational Status:** Offline-default unless an explicit transport/refresh job is executed; live Docker containers currently operate on the `5` synthetic fixtures rather than live external feeds.
