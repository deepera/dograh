# Bug fix — knowledge base chunk retrieval silently loses half its results

## 1. Summary

Knowledge base vector search returns roughly **half** the chunks it should. Confirmed on this production database, not predicted: measured **recall@5 = 50.7%** against exact search over the 336 chunks of the 熊本防災 knowledge base.

The report in `tmp/issue-c.md` diagnosed the cause correctly and proposed a fix applied by hand to the database (`REINDEX` plus `ALTER DATABASE … SET ivfflat.probes = 100`, then an API restart). This document specifies a fix in the codebase instead, and corrects two points in the original analysis.

## 2. Root cause

Three things compound:

1. **The index is trained on an empty table.** `dc33eef8dabe_add_document_tables.py:142` creates `ix_kb_chunks_embedding_ivfflat` as IVFFlat with `lists=100`. IVFFlat is a *trained* index: k-means centroids are computed from whatever rows exist at build time. At migration time there are none, so the centroids carry no information about the vectors later inserted. `api/db/models.py:1453` declares the same index, so a fresh database reproduces it.
2. **Nothing sets `ivfflat.probes`.** The search in `api/db/knowledge_base_client.py:424-449` issues raw SQL with no session parameters, so probes stays at its default of **1** — one inverted list out of 100 is examined per query.
3. **The planner has already switched to the index.** The original report expected recall to hold until the table was analysed. It has been: `last_autoanalyze = 2026-08-09 12:46`, `idx_scan = 346`. The failure is live, not pending.

Nothing errors. The query returns rows, similarity scores look reasonable, and the missing chunks are simply never considered.

## 3. Evidence

### 3.1 Production, as it stands

30 query vectors, recall@5 against exact search, on the 336 real chunks: **50.7%** with the index as built. The production table was not modified; the HNSW comparison was made on a session-local copy.

### 3.2 At scale, in a scratch database

336 rows is too small to exercise the index the way a real knowledge base will, so the bug and the fix were reproduced on **10,000 clustered 1536-dimension vectors** across 50 organizations, in a throwaway database. The index path was forced (`enable_seqscan = off`) so every figure measures the index rather than a sequential scan. Harness: `recall-harness.sql` in this directory.

| Configuration | recall@5 |
|---|---|
| IVFFlat built on an **empty** table, `probes=1` — what the migration produces | **42.0%** |
| IVFFlat built **after** the rows exist, `probes=1` | 100% |
| IVFFlat built on an empty table, `probes=100` — the workaround | 100% |
| **HNSW built on an empty table, `ef_search=40`** (pgvector default) | **100%** |
| HNSW built on an empty table, `ef_search=100` | 100% |

The second row isolates the cause beyond argument: the same index type, the same data, the same `probes=1` — the only difference is whether rows existed when the index was built. Training is the defect, not the probe count.

## 4. Why not the database-side workaround

It works, and for an urgent production repair it is the right emergency action. As a permanent fix it has four problems:

- **It lives outside the repository.** Every deployment — each client instance, every developer database, CI — reproduces the broken index from the migration and needs a human to remember the repair.
- **It is not permanent, despite the report's claim.** IVFFlat centroids are fixed at build time. They are correct for the data present when `REINDEX` ran and drift as the knowledge base grows or changes, so recall decays again. Any recurrence is silent, exactly like the original.
- **`ALTER DATABASE … SET ivfflat.probes = 100` is database-wide.** It applies to every connection, every query, and any IVFFlat index added later.
- **`probes = lists` means the index is doing nothing.** Scanning all 100 lists is exact search with extra steps: the index costs maintenance and memory while providing no acceleration. If exact search is what we want at this size, saying so honestly beats an index configured to imitate it.

## 5. The fix

### 5.1 Replace IVFFlat with HNSW (`api/db/models.py`, new migration)

HNSW has **no training phase**. The graph is built incrementally as rows are inserted, so creating it on an empty table is correct by construction — which removes the entire class of bug rather than compensating for it. No rebuild is ever needed after a knowledge base import.

- Change the index in `models.py:1445-1458` to `postgresql_using="hnsw"` with `vector_cosine_ops`, keeping pgvector's defaults (`m=16`, `ef_construction=64`).
- Add a migration that drops `ix_kb_chunks_embedding_ivfflat` and creates the HNSW index.
- pgvector **0.8.5** is installed, comfortably above the 0.5.0 that introduced HNSW.

### 5.2 Set search parameters in the query path (`api/db/knowledge_base_client.py`)

Recall becomes a property of the query, set in code, rather than of the database's configuration:

- `SET LOCAL hnsw.ef_search` before the search, from a configurable value (pgvector's default is 40; 100 is a reasonable starting point for this workload). `SET LOCAL` scopes it to the transaction, so the search must run inside one — the current code uses a raw asyncpg connection without an explicit transaction.
- `SET LOCAL hnsw.iterative_scan = 'strict_order'` — see §5.3.

### 5.3 Iterative scan is mandatory, not a precaution

The search filters by `organization_id`, and optionally by `document_id`, `document_uuid` and `embedding_model` (`knowledge_base_client.py:380-421`). An approximate index scan applies those filters **after** retrieving its candidates, so a selective filter can leave nothing behind.

Measured on the 10k-vector database, filtering to one organization (2% of rows), 50 queries asking for 5 results each:

| Configuration | rows returned | recall@5 |
|---|---|---|
| exact search | 250 / 250 | — |
| HNSW, `iterative_scan = off` | **0 / 250** | **0%** |
| HNSW, `iterative_scan = strict_order` | 250 / 250 | 95.6% |

Not degraded results — **no results at all**. `EXPLAIN` confirms why: `Index Scan … Filter: (organization_id = 7)`, so 40 candidates are fetched and then filtered down to roughly nothing.

This matters more than it first appears: **the failure is introduced by the fix**. Today the planner is not using the index for filtered queries at 336 rows, so nobody sees it. Ship HNSW without `hnsw.iterative_scan = 'strict_order'` and the first knowledge base large enough to earn an index scan starts returning empty results. `strict_order` resumes scanning until enough rows pass the filter and preserves the exact `ORDER BY` semantics the query relies on; `relaxed_order` is faster and would silently corrupt the ranking.

### 5.4 Cleanup for any database that received the workaround

This production database has **not** had it applied (`pg_db_role_setting` is empty for `postgres`). Any database that did should run `ALTER DATABASE <db> RESET ivfflat.probes` after the migration, since the setting will otherwise sit there applying to an index that no longer exists.

## 6. Out of scope

The report raises two other matters, both worth their own rounds:

- **`.txt` uploads corrupt Japanese** — dakuten stripped, most kanji lost — while reporting success (upstream issue #634). A silent data-corruption path deserves its own analysis.
- **Allowing `.md` upload in the UI**, which requires forcing `text/markdown` by file extension because browsers report no MIME type for `.md` (upstream issue #630). Without that forcing, `.md` falls into the `.txt` path above.

## 7. Verification

1. **Recall.** Re-run the measurement in §3 after the migration: recall@5 against exact search must be 100% on the existing 336 chunks.
2. **A fresh database is correct without intervention.** Run the migrations on an empty database, import a knowledge base, and confirm recall without any `REINDEX` or database-level setting — the property the current code fails.
3. **Filtered search.** With chunks from two organizations present, confirm a filtered query returns a full `LIMIT` worth of correctly ordered results.
4. **The index is used.** `EXPLAIN` shows an index scan on the HNSW index, so the fix is not masked by the planner falling back to a sequential scan at this small size.
5. **No regression in ingestion.** Import a document and confirm chunks are written and immediately searchable — HNSW indexes on insert, so no post-import step exists to forget.

## 8. Open questions

1. **Should the index exist at this size?** At 336 chunks a sequential scan is sub-millisecond and exact. HNSW earns its place in the tens of thousands. The recommendation keeps it because knowledge bases grow and the index is now correct at every size — but a deployment that will never grow loses nothing by dropping it.
2. **`ef_search` default.** 100 is a starting point, not a measured optimum; the trade against latency should be checked once a knowledge base is large enough for it to matter.
3. **Upstream.** Both this and the `.txt` corruption are upstream defects. Fixing them in our fork adds to what we carry — worth proposing upstream, as with the pipecat changes in Round 0003.
