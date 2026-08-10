# Round 0004: Fix a bug regarding knowledge base chunks indexing

## User Prompts

### Rewrite the requirements file

The bug information is provided in the `tmp/issue-c.md` file. It is written in Chinese. The solution is a workaround which directly modifies the database schema. Please analyze the bug again, figure out a more elegant solution which modifies the codebase rather than the database schema, then rewrite the requirements file in English. The output file will be named `00-bugfix-knowledge-base-chunks-indexing.md` under the subpath for this round under `agent/plans`.

### Verify the solution and write the implementation plan

Review the requirements file, verify the solution, and write the implementation plan. The implementation plan will be named `01-implementation-plan-knowledge-base-chunks-indexing.md` under the subpath for this round under `agent/plans`.

Review the implementation plan, ask for my confirmation, and update the implementation plan in response to the review.

### Implement the plan

Implement the plan and run the tests. If tests pass, apply the changes to the production environment.
### Answers to the open issues

2. Yes, we drop the index no matter what and then re-create it.

4. Take your suggestion.

5. Take your suggestion.

6. Take your suggestion.

(4 was "confirm the test database has pgvector before committing to the SET LOCAL test"; 5 was "say in the migration docstring that the downgrade knowingly restores a defective index"; 6 was "read the entrypoint and answer whether migrations run automatically rather than listing it as a question".)

### Confirm the deployment story

Before committing, I would like to confirm one more thing. If I pull the latest version in another server, then build the image and restart the services, will the fix be applied without any other operation?

### Commit and release

Keep it as is. Commit the round. Fast forward branch shuwa-main to the same commit of shuwa-current. Tag the latest shuwa-main as shuwa-0.0.3. Then push both branches and all the tags.

## Summary

**The bug.** `knowledge_base_chunks.embedding` carried an IVFFlat index created by a migration against an empty table. IVFFlat is a *trained* index — its centroids come from the rows present when it is built — so centroids trained on nothing describe nothing, and the application never set `ivfflat.probes` either, leaving it at 1 of 100 lists. Measured on production: **recall@5 = 50.7%**. Half the matches were never considered, with no error and plausible-looking scores.

The reporter's fix was manual database surgery (`REINDEX` + `ALTER DATABASE … SET ivfflat.probes = 100` + restart). Two of their claims did not survive checking: the failure was described as pending "once ANALYZE runs" when the table had already been autoanalyzed and `idx_scan` stood at 346, and the repair was described as permanent when IVFFlat centroids drift as data changes.

**Verification at scale changed the design.** 336 rows cannot exercise an ANN index — the planner picks a sequential scan — so the bug and fix were reproduced on 10,000 clustered 1536-dimension vectors in a throwaway database with the index path forced. IVFFlat built on an empty table: 42.0%. The same index built *after* the rows exist: 100%. That control settles the diagnosis. HNSW built on an empty table: 100%, because HNSW has no training step at all.

The filtered case produced the round's most important finding, and it reversed an earlier retraction. At 336 rows I could not reproduce post-filter under-retrieval and downgraded it to a scale-dependent risk. At 10k with a 2% tenant filter, HNSW **without** `hnsw.iterative_scan` returns **zero rows** — not degraded recall, nothing at all. So the fix would have introduced a worse bug than the one it repaired.

**Result.** HNSW in the model plus a migration, `SET LOCAL hnsw.ef_search` and `hnsw.iterative_scan = 'strict_order'` in the query path, `KB_HNSW_EF_SEARCH` default 100 (measured: 40 suffices unfiltered, more helps filtered at no latency cost). Five tests, the two that matter asserting against the database rather than the code, since both failure modes are silent. Production went from 50.7% to **100%** recall, migration applied automatically by the API entrypoint.

**One caveat found by testing the deployment question rather than answering it.** The fix now depends on pgvector ≥ 0.8.0. On 0.7.4, `SET hnsw.iterative_scan = 'strict_order'` is **accepted and silently ignored** — Postgres treats an unknown dotted name as a placeholder — so a server with an older pgvector gets the HNSW half of the fix and none of the filtering half, with nothing to indicate it. `deploy/shuwa` pins Postgres as the moving tag `pgvector/pgvector:pg17`, and `make build-api` never touches that container. A startup version guard was proposed and deliberately declined for now.
