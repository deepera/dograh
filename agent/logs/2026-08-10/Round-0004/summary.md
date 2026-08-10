# Round 0004 Summary

## Description

Knowledge base vector search silently returned about half the chunks it should. Fixed in the codebase — replacing a structurally wrong index — rather than by the manual database repair the bug report proposed. Deployed to production.

## Work done

- **`api/db/models.py`** — the vector index is now HNSW (`ix_kb_chunks_embedding_hnsw`), with the reasoning in the comment. The comment it replaced explained how to *choose* between IVFFlat and HNSW, which is what led to the wrong choice.
- **`api/alembic/versions/b3d7c1a95e42_kb_chunks_hnsw_index.py`** — tolerant drop (`IF EXISTS`) and unconditional create, so it converges on databases in unknown states. The docstring states that `downgrade()` knowingly restores a defective index and roughly halves recall.
- **`api/db/knowledge_base_client.py`** — `SET LOCAL hnsw.ef_search` and `hnsw.iterative_scan = 'strict_order'` before the search, with the zero-rows measurement recorded in the comment so the second is not later removed as redundant.
- **`api/constants.py`** — `KB_HNSW_EF_SEARCH`, default 100.
- **`api/tests/test_knowledge_base_vector_index.py`** — 5 tests; the two that matter assert against the database, not the code.
- **`agent/plans/2026-08-10/Round-0004/`** — requirements, implementation plan, and `recall-harness.sql`, the reproducible experiment.

## Verification

- **35 tests pass**, run against a throwaway pgvector container on its own network — the fixtures create databases, which should not happen near production.
- **Production, measured the same way before and after with the index path forced: 50.7% → 100% recall@5.**
- The migration applied automatically from the API entrypoint, confirmed in the container's logs rather than inferred from the service being up.

## Notes for future reference

- **IVFFlat is a trained index; HNSW is not.** An IVFFlat index created by a migration against an empty table has centroids describing nothing. This is a structural error, not a tuning one, and no amount of `probes` fixes the cause — only the symptom. Never create IVFFlat in a migration.
- **The control that settled the diagnosis**: the same index type, same data, same probe count, built *after* the rows exist → 100% versus 42%. When a claim about an index is contested, building both is cheap and ends the argument.
- **336 rows cannot test an ANN index.** The planner picks a sequential scan, so every measurement at that size proves exact search. Force the path (`enable_seqscan = off`) or generate scale — `recall-harness.sql` does the latter.
- **ANN + a selective filter returns nothing.** Post-filtering removes the candidates: 0 rows of 250 at a 2% filter without `hnsw.iterative_scan`. Any filtered vector search needs iterative scanning, and this failure appears only once the table is big enough for the planner to prefer the index.
- **`SET LOCAL` for an unknown dotted GUC is silently accepted.** On pgvector 0.7.4, `SET hnsw.iterative_scan` succeeds, `SHOW` reads it back, and it does nothing. The fix therefore requires pgvector ≥ 0.8.0 and cannot detect its own absence — a startup version guard was proposed and declined for now.
- **Generating test vectors in SQL**: a `LATERAL` subquery with no correlation is hoisted and evaluated once, producing thousands of identical vectors. Correlate it (`0*outer.col`) or the data is worthless — this cost one full generation run before it was noticed.
- The deployment's Postgres is the moving tag `pgvector/pgvector:pg17`, and `make build-api` never touches it, so a server's pgvector version is whatever it pulled whenever it last pulled.
