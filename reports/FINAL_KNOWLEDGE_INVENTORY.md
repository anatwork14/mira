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
## 4. Post-Integration Operational Database (`feat/mira-final-integration`)
- **Live `/var/lib/mira/knowledge.db` (via `/api/knowledge/health`):**
  - **Knowledge Revision:** `167`
  - **Active Evidence Records:** `167` (`5` synthetic fixtures + `130` `ReviewedSoftwareCatalog` software records + `32` EN+VI guidance cards)
  - **Entities:** `306`
  - **Relationships:** `137` (`130` `PUBLISHED_BY` + `7` `OFFICIAL_SOURCE_FOR`)
  - **Revoked Evidence:** `0`
  - **Database Size:** `262,144` bytes (`256K` + `32K` shm)
- **LocalE5 Status:**
  - **Host `.venv` (`LocalE5` + `sentence_transformers`):** `167/167` embedded (`semantic_status="ready"`), verified with `models/multilingual-e5-small`.
  - **Slim Docker Containers (`mira-proxy`, `mira-dashboard`):** `e5_status="unavailable"` (graceful fallback when `torch`/`sentence_transformers` are omitted to preserve the ~46–68 MiB container footprint); `exact` + `lexical` (FTS5) + `graph` retrieval remain active (`p50=1.25 ms`, `p95=1.47 ms`).
