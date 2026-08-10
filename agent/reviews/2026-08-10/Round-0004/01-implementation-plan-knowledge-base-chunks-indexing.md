# Review — implementation plan, knowledge base chunk indexing

Reviewing `agent/plans/2026-08-10/Round-0004/01-implementation-plan-knowledge-base-chunks-indexing.md`.

**Verdict:** the change set is small, correct, and the verification section does the thing that matters most — it retracts a claim from the requirements that could not be reproduced. Issues 1 and 2 should be settled before implementation; 3–6 are smaller.

## Issues

### 1. Nothing proves the fix on the path that is actually broken — **high**

Every recall measurement, before and after, was taken on a **session-local copy** or on the production table under `enable_indexscan = off`. §5.5 then admits the planner may keep choosing a sequential scan at 336 rows — in which case the post-deployment measurement returns 100% because the query is exact, and says nothing about whether HNSW is working.

So the plan can complete, report success, and leave the real question — does the HNSW index return the right rows when the planner uses it — untested on the real table. That is the same shape as the original bug: a green result that measures the wrong thing.

**Refinement:** make the post-deployment check force the index path (`SET enable_seqscan = off` for the measurement) and record recall under it. If the planner will not use the index even when pushed, say so explicitly in the round record — that is a legitimate outcome meaning "correct but currently unexercised", and quite different from "verified".

### 2. The migration renames the index, and the rename is load-bearing — **high**

§2.1 renames to `ix_kb_chunks_embedding_hnsw`, which is right. But `models.py` and the migration are two places, and §7 already worries about them drifting. If the migration drops `ix_kb_chunks_embedding_ivfflat` and a database somewhere does not have that index under that name — a database built by `create_all` from a newer `models.py`, or one where the emergency `REINDEX` was done differently — the drop fails and the migration aborts.

**Refinement:** make the drop tolerant (`DROP INDEX IF EXISTS`) and the create explicit. A migration that fails on a database in an unexpected state is worse than one that converges: this fix will be applied to several deployments in unknown condition, including whichever one already received the manual workaround.

### 3. `ef_search = 100` is asserted without a basis — **medium**

§2.4 sets the default to 100 against pgvector's 40, and requirements §8.2 admits it is "a starting point, not a measured optimum". But the measurement that produced 100% recall used **default** `ef_search` — the plan therefore has evidence for 40 and none for 100.

**Refinement:** either default to 40, which is what was measured, or measure at 100 and record the latency difference. Shipping an unmeasured value while claiming the fix is verified overstates what is known — and the whole point of this round is that a silently wrong retrieval parameter caused the bug.

### 4. §4.1's test is described but not located — **medium**

The most valuable test — proving `SET LOCAL` took effect on the same connection — needs a database with pgvector to be meaningful, and the plan does not say whether the unit suite has one. `api/tests/` runs against `api/.env.test`; if that database lacks the extension, the test cannot exist as written and will be quietly downgraded to "assert the SQL string was issued", which §4.1 explicitly calls insufficient.

**Refinement:** confirm the test database has pgvector before committing to §4.1's form, and if it does not, say what the fallback is.

### 5. Rollback restores a known-broken index without a warning path — **low**

§6 is honest that rolling back reinstates 50.7% recall. Worth going one step further: if someone rolls back, retrieval silently degrades again with nothing in the logs. A line in the migration docstring — that the downgrade path is knowingly restoring a defective index — costs nothing and puts the warning where the person rolling back will be looking.

### 6. Open question 1 is a blocker dressed as a question — **low**

Whether migrations run automatically on API start determines whether step 5.2 exists at all. If they do not and the operator assumes they do, the deploy completes, the index is unchanged, and the recall check in 5.4 fails in a way that looks like the fix did not work. This is answerable in a minute by reading the API image's entrypoint, and should be answered before deployment rather than listed.

## Also checked, no issue

- **Retracting the §5.3 filtering claim** is the strongest part of the plan: the attempt to reproduce it is described, the negative result is reported, and the requirement is marked for softening rather than left overstated.
- **`strict_order` over `relaxed_order`** is correctly justified — relaxed ordering would silently corrupt the ranking this endpoint returns.
- **Not using `CONCURRENTLY`** is right for Alembic's transactional migrations, and the escape hatch for a large deployment is documented rather than left implicit.
- **Leaving the four call sites untouched** confirms the fix sits below their interface, which is what makes it a small change.
- **The scope boundary** against the `.txt` corruption issue holds; that is a separate defect with its own analysis.

---

## Verification at scale, and response

The two blocking issues were settled by experiment rather than argument: 10,000 clustered 1536-dimension vectors across 50 organizations in a throwaway database, index path forced. The harness is kept beside the plan as `recall-harness.sql`.

| Issue | Outcome |
|---|---|
| 1 — nothing proved the fix on the broken path | Settled. IVFFlat built on an empty table scores **42.0%** recall@5 with the index actually used; the same index type built *after* the rows exist scores **100%**, isolating training as the cause; HNSW built on an empty table scores **100%**. The plan's §5.5 hedge about the planner is now backed by a measurement that does not depend on it. |
| 3 — `ef_search = 100` was asserted | Settled, and the answer is nuanced: unfiltered, the pgvector default of 40 already reaches 100%, so 40 would suffice. Filtered, recall improves with `ef_search` (95.6% → 96.4% → 97.2% at 40/100/200) at no measurable latency cost here. 100 stays, now with a measured basis. |

**The experiment also overturned the review's own framing of the filtering issue.** This review accepted the plan's retraction — that post-filter under-retrieval is a "scale-dependent risk" rather than a defect. At 10,000 rows with a 2% tenant filter, HNSW without `iterative_scan` returns **zero rows**, not merely fewer. The requirement is upgraded from precaution to mandatory, and the plan now says plainly that shipping HNSW without it would introduce a worse bug than the one being fixed.

**A third finding, unprompted by any issue:** building IVFFlat on 10,000 populated rows fails at the default `maintenance_work_mem` (`65 MB required, 64 MB available`). The `REINDEX` the original report calls a one-off needs DBA tuning on any real knowledge base — another reason the workaround is not the permanent answer.

Issues 2, 4, 5 and 6 remain open pending confirmation.

### Response to the remaining issues

| Issue | Resolution |
|---|---|
| 2 — load-bearing rename | §2.2 now drops with `DROP INDEX IF EXISTS` and recreates unconditionally, with the reasoning recorded: this migration will meet databases in unknown states, and one that aborts because an index is already gone is worse than one that converges. |
| 4 — is the test feasible? | **Verified, not assumed.** `api/conftest.py:153` runs the Alembic migrations against the test database, and `dc33eef8dabe_add_document_tables.py:26` executes `CREATE EXTENSION IF NOT EXISTS vector`. The test database therefore has pgvector, the chunks table and the index, so §4.1 stands as written and needs no fallback. |
| 5 — silent rollback | The migration docstring must state that `downgrade()` knowingly restores a defective index and with it 42% recall — silently, with nothing in the logs. Put where a person mid-rollback is already reading. |
| 6 — blocker dressed as a question | **Answered by reading the image.** `CMD` is `scripts/start_services_docker.sh`, whose step 2 is `alembic -c api/alembic.ini upgrade head`: migrations run automatically when the API container starts. Deployment step 5.2 is not a separate action, and the plan now asks the operator to confirm from the container logs that the migration ran rather than inferring it from the service being up. |

All six issues are closed, and §8 of the plan no longer carries a blocking question. The single remaining decision is whether to offer the fix upstream, which is a judgement about maintenance cost rather than anything this review can settle.

**Status: ready to implement.**
