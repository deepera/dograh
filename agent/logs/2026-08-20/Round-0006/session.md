# Round 0006: Rebase the fork onto upstream 689ca048

## User Prompts

### Pull upstream and rebase

Now let's work on the dograph-shuwa project. I would like to pull the latest main branch from the upstream and rebase shuwa-current to it.

Assistant: Done, in both repositories, and one real problem surfaced on the way.

**Before touching anything**, compared what we change against what upstream changed. Five paths overlap: `api/db/models.py`, `api/services/configuration/registry.py`, `api/services/pipecat/service_factory.py`, `ui/src/components/ServiceConfigurationForm.tsx` and the `pipecat` pin. Upstream's edits to the three shared code files all come from `7cfe2b26` (realtime temperature) and `0474df01` (telephony UX), and they land on classes we do not touch — so the overlap was in the same files, not the same code.

**`aafcf752` was the one to check**, since it changes how the Stasis application name is derived and our Asterisk dialplan hard-codes that name. It is explicitly backwards-compatible: rows with no `stasis_app_name` keep running on `app_name`, "which is what their dialplan already routes into". Our configuration is such a row, so telephony is unaffected.

**pipecat first**, because the superproject records its SHA. Checked whether the patch is still needed — upstream has not touched `src/pipecat/services/minimax/` since our base, so it is. Rebased `shuwa/minimax-japanese` onto the new `ca89ca3c2`; the patch replayed **byte-identical**, verified by diffing against the archived pre-rebase branch. `cae417827` → `c6cffed02`.

**Then the fork.** All 8 commits replayed onto `689ca048`. One conflict, the `pipecat` pointer, which is the expected one: our `f9a6e75d` is the only commit that moves the pin, and it moves it from upstream's base to ours, so the rebased equivalent is the rebased pipecat commit on upstream's new base.

**The problem: the rebase created a second Alembic head.** Our `b3d7c1a95e42` (HNSW index) and upstream's new `d4b83a1f6c27` (telephony trunks) both descend from `c7a1e4f93b26`. `alembic upgrade head` fails outright with two heads, and `scripts/start_services_docker.sh` runs exactly that under `set -e` — so the api container would have refused to start. Established by running alembic against both trees (one head before, two after) and reproducing the failure offline, not by reading the graph.

Fixed with a **merge revision** rather than by re-parenting our migration onto upstream's. Re-parenting is the tidier-looking fix and is wrong here: the live database is already stamped `b3d7c1a95e42`, so alembic would have concluded it was at head and never created the telephony trunks table — a missing relation at runtime instead of a loud failure at boot. The reasoning is written into the migration's docstring, since the next person to hit this will reach for the same wrong fix.

**Verified against a throwaway Postgres and Redis** — the live database was never touched. Full api suite on the rebased tree with the rebased pipecat on the path: **2012 passed**, against a pre-rebase baseline of **1684** on the same image. Diffing the two failure lists rather than eyeballing the counts: **no regressions**. The 31 shared failures are `test_ts_bridge` and `test_mcp_save_workflow`, which fail identically before and after because the runtime image has no `typescript` package; the one extra failure is a new parametrization upstream added (`noveum`) hitting that same missing package.

Not deployed: the live stack still runs pre-rebase code, and rebuilding the api image will apply `d4b83a1f6c27` to the live database on recreate.

### Commit the round

Commit the round. Record the changes in pipcat in the dograh-shuwa round files.

Assistant: Committed, with the pipecat side recorded here — the submodule carries no round log of its own, and a pin that moved needs a reason attached to it somewhere.
