# Implementation plan — knowledge base chunk indexing

Implements `00-bugfix-knowledge-base-chunks-indexing.md`. That document holds the diagnosis and the measurements; this one is the change set, the order, and the checks.

## 1. Verification of the proposed solution

Everything the requirements assume was checked against the running production database before writing this plan.

| Claim | Result |
|---|---|
| pgvector supports HNSW here | version **0.8.5** (HNSW needs ≥ 0.5.0) |
| `hnsw.ef_search` is settable | `SET` / `SHOW` → `100` ✓ |
| `hnsw.iterative_scan` exists | `SET` / `SHOW` → `strict_order` ✓ (needs ≥ 0.8.0) |
| HNSW fixes recall on the real data | **100%** recall@5 versus exact, built on a session-local copy of the 336 vectors |
| Current state is broken, not about to break | recall@5 **50.7%**, `last_autoanalyze 2026-08-09`, `idx_scan 346` |

### 1.1 Reproduced at scale

336 production rows cannot exercise the index — the planner picks a sequential scan, so measurements there prove exact search rather than the fix. The bug and the fix were therefore reproduced on **10,000 clustered 1536-dimension vectors across 50 organizations** in a throwaway database, with `enable_seqscan = off` forcing the index path. Harness kept as `recall-harness.sql` beside this plan.

| Configuration | recall@5 |
|---|---|
| IVFFlat built on an empty table, `probes=1` — what the migration produces | **42.0%** |
| IVFFlat built after the rows exist, `probes=1` | 100% |
| HNSW built on an empty table, `ef_search=40` | 100% |

The middle row is the control that settles the diagnosis: same index type, same data, same probe count — only the training differs.

### 1.2 Two findings that change this plan

**Iterative scan is mandatory, not precautionary.** Filtering to one organization (2% of rows), asking for 5 results across 50 queries:

| Configuration | rows returned | recall@5 |
|---|---|---|
| exact | 250 / 250 | — |
| HNSW, `iterative_scan = off` | **0 / 250** | **0%** |
| HNSW, `iterative_scan = strict_order` | 250 / 250 | 95.6% |

`EXPLAIN` shows `Index Scan … Filter: (organization_id = 7)` — post-filtering removes essentially every candidate. So shipping HNSW *without* `hnsw.iterative_scan` would introduce a worse bug than the one being fixed: not degraded recall, empty results. §2.3 is no longer optional.

**The workaround does not scale.** Building IVFFlat on 10,000 populated rows **failed** at the default `maintenance_work_mem`: `memory required is 65 MB, maintenance_work_mem is 64 MB`. The `REINDEX` step the original report describes as a one-off therefore needs DBA tuning on any knowledge base of consequence — a further argument against carrying it as the permanent fix.

## 2. Changes

### 2.1 `api/db/models.py` — the index declaration

Replace the IVFFlat index (`:1450-1458`) with HNSW, keeping pgvector defaults:

```python
Index(
    "ix_kb_chunks_embedding_hnsw",
    "embedding",
    postgresql_using="hnsw",
    postgresql_ops={"embedding": "vector_cosine_ops"},
),
```

Rename rather than reuse `ix_kb_chunks_embedding_ivfflat`: the name states the method, and a mismatched name is how someone later concludes the migration did not run. Update the comment above it — it currently explains when to choose IVFFlat versus HNSW, and should instead say why HNSW is the only correct choice for an index created by a migration on an empty table.

### 2.2 New Alembic migration

- `down_revision` = current head. Determine it with `alembic heads` rather than reading the directory; several branches exist in `api/alembic/versions/`.
- `upgrade()`: `DROP INDEX IF EXISTS ix_kb_chunks_embedding_ivfflat`, then create `ix_kb_chunks_embedding_hnsw`. **Drop unconditionally and tolerantly**: this migration will meet databases in unknown states — one that received the emergency `REINDEX`, one built by `create_all` from a newer `models.py`, one where the index was renamed by hand. A migration that aborts because an index it wanted to remove is already gone is worse than one that converges on the intended state.
- `downgrade()`: the reverse, restoring the IVFFlat index exactly as it was — a downgrade should return the schema to its previous shape even though that shape is the bug.
- **Docstring must say what the downgrade does.** Reinstating the IVFFlat index restores 42% recall silently: retrieval degrades with nothing in the logs and no error anywhere. Whoever is reading a migration during a rollback is exactly the person who needs to know that, and the docstring is where they will be looking.
- **Do not use `CONCURRENTLY`.** Alembic runs migrations inside a transaction and `CREATE INDEX CONCURRENTLY` cannot run in one. The table is small here (336 rows); for a deployment where the lock would matter, the operator can build the index by hand and stamp the revision. Say this in the migration's docstring rather than leaving the next person to discover it.
- Build cost: HNSW is slower to build than IVFFlat and uses `maintenance_work_mem`. Irrelevant at this size; worth a comment for a large knowledge base.

### 2.3 `api/db/knowledge_base_client.py` — search-time parameters

In `search_similar_chunks` (`:355`), before the `fetch`:

```python
await raw_connection.driver_connection.execute(
    f"SET LOCAL hnsw.ef_search = {int(KB_HNSW_EF_SEARCH)}"
)
await raw_connection.driver_connection.execute(
    "SET LOCAL hnsw.iterative_scan = 'strict_order'"
)
```

Two things to get right:

- **`SET LOCAL` outside a transaction is a silent no-op.** It applies only within one, and Postgres emits a warning rather than an error. The method opens `async with self.async_session()` and calls `await session.connection()`, which begins a transaction — so this should hold, but "should" is what created the original bug. §4.1 makes it a test, not an assumption.
- `strict_order` preserves the exact `ORDER BY` semantics the query already relies on. `relaxed_order` is faster and returns rows out of order, which would silently corrupt the ranking this endpoint returns.

### 2.4 Configuration

Add `KB_HNSW_EF_SEARCH` to `api/constants.py`, read with `os.getenv` alongside its neighbours, default **100**.

That default is now measured rather than asserted. Unfiltered, pgvector's default of 40 already gives 100% recall, so 40 would do. Filtered — the case that matters once several organizations share the table — recall rises with `ef_search` at no measurable latency cost at this size:

| `ef_search` (filtered, `strict_order`) | recall@5 | 50 queries |
|---|---|---|
| 40 | 95.6% | 0.98s |
| 100 | 96.4% | 0.84s |
| 200 | 97.2% | 0.84s |

100 is the reasonable middle: better than the default where it counts, and short of the point where the extra work would start to show on a larger table.

## 3. What is deliberately not changed

- **The four call sites** of `search_similar_chunks` (`openai_service.py:141`, `azure_openai_service.py:125`, `tools/knowledge_base.py:281`, `routes/knowledge_base.py:417`) are untouched: the fix lives entirely below their interface.
- **No REINDEX, no `ALTER DATABASE`, no restart procedure.** The point of the change is that a deployment needs none of them, now or after any future import.
- **The `.txt` corruption and `.md` upload issues** from the original report stay out of scope (requirements §6).

## 4. Tests

### 4.1 The parameters actually reach the connection

The highest-value test, because the failure mode is silence. In a transaction, call the search path and assert `SHOW hnsw.ef_search` on the **same connection** returns the configured value. A test that only asserts the SQL was issued would pass while `SET LOCAL` did nothing.

**This is feasible here** — verified rather than assumed. `api/conftest.py` creates the test database from `template0` and runs the Alembic migrations against it (`run_migrations`, `:153`), and `dc33eef8dabe_add_document_tables.py:26` executes `CREATE EXTENSION IF NOT EXISTS vector`. So the test database has pgvector, the chunks table and the vector index, and the test can assert against a real connection. No fallback is needed.

### 4.2 The index is HNSW

Assert the declared index in `models.py` uses `postgresql_using="hnsw"`, and — where the test database has pgvector — that after migration `pg_indexes.indexdef` for the chunks table contains `USING hnsw`. This is what catches a future auto-generated migration quietly reintroducing IVFFlat.

### 4.3 Recall, as a script rather than a unit test

Recall needs real vectors, so it does not belong in the unit suite. `recall-harness.sql` beside this plan is the repeatable form: it generates its own data in a throwaway database, builds all three index variants and reports recall with the index path forced. Run it against a scratch database when changing anything about the index or the search parameters. On production, run the smaller measurement from requirements §3.1 before and after the migration — with `enable_seqscan = off`, so the figure reflects the index rather than exact search at 336 rows.

## 5. Deployment

1. `cd ../deploy/shuwa && make build-api` — the migration and the client change both ship in the API image.
2. **Migrations run automatically** — verified: the image's `CMD` is `scripts/start_services_docker.sh`, whose step 2 is `alembic -c api/alembic.ini upgrade head`. Recreating the API container applies the migration; there is no separate step and no manual `scripts/migrate.sh` invocation.
3. Recreate the API container and confirm from its logs that the migration ran, rather than assuming — a failed migration in an entrypoint is easy to miss when the service then starts anyway.
4. Run the recall script (§4.3) against production and confirm 100%.
5. `EXPLAIN` a representative search and confirm an HNSW index scan — at 336 rows the planner may still prefer a sequential scan, which is correct and fast, but it means the index is not being exercised and the recall figure proves exact search rather than the fix. Note which of the two you saw.
6. No `RESET ivfflat.probes` is needed here — `pg_db_role_setting` is empty for this database. Any deployment that received the emergency workaround needs it after migrating.

## 6. Rollback

The migration's `downgrade()` restores the IVFFlat index, and reverting the image restores the client. Rolling back reinstates the 50.7% recall, so it is a way to unblock a deployment problem, not a resolution.

## 7. Risks

- **The planner may not use the new index at this size**, making the production recall measurement prove exact search rather than HNSW. Mitigated by §5.5 recording which plan was seen; the session-local HNSW test in §1 already measured the index path directly.
- **`SET LOCAL` silently doing nothing** if the session is not in a transaction — the single most likely way this fix appears to work without working. Covered by §4.1.
- **A future `alembic revision --autogenerate`** will compare `models.py` against the database; if the model and migration disagree in any detail, it will emit a spurious index change. Keep the two definitions identical.

## 8. Open questions

**None blocking.** The four raised in review are settled: the drop is unconditional and tolerant (§2.2), the downgrade warning goes in the migration docstring (§2.2), the test database has pgvector so §4.1 stands as written, and migrations run automatically from the image's entrypoint (§5.2).

One decision remains, and it is a judgement rather than a fact: **should this go upstream?** The index is wrong in `dograh-hq/dograh` for every deployment, not only ours, and the filtered-search finding is worth more to them than to us — they will hit it sooner, with more tenants per table. Carrying the fix in the fork costs a rebase on every bump, exactly as with the pipecat changes in Round 0003.
