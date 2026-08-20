# Round 0006 Summary

## Description

The fork moves from upstream `c3a53f7a` to `689ca048`, 29 commits. Our 8 commits and our one pipecat patch replay onto it unchanged; the only new code this round is a migration that exists because rebasing put two Alembic migrations on the same parent.

## Work done

- **`shuwa-current` rebased onto `689ca048`.** All 8 commits replayed. One conflict, the `pipecat` pointer — the expected one, and the only one.
- **`api/alembic/versions/8295ed5886f9_merge_kb_hnsw_index_with_upstream_.py`** — a merge revision joining our `b3d7c1a95e42` (HNSW index) to upstream's new `d4b83a1f6c27` (telephony trunks). No schema change; it exists to make the graph single-headed again.
- **`main` fast-forwarded** to `upstream/main`. `archive/pre-rebase-round-0006` marks the old tip in both repositories.

### pipecat

The submodule keeps no round log, so its side of the round is recorded here.

- **The patch is still needed.** Checked before rebasing it: upstream has not touched `src/pipecat/services/minimax/` since our base, so nothing has been fixed out from under us. (`AGENTS.md` asks for this check, and Round 0002's I5 is the worked example of retiring a patch that upstream had already fixed.)
- **`shuwa/minimax-japanese` rebased** from `2b2b9d528` onto upstream's new `ca89ca3c2`. `cae417827` → **`c6cffed02`**, one commit, replayed **byte-identical** — verified by diffing the rebased commit against the archived pre-rebase branch, not by reading the rebase output.
- **The fork's pin now records `c6cffed02`.** It must be pushed **before** the SHA referencing it, or clones break with `reference is not a tree`; and the workspace superproject's pin of `dograh-shuwa` moves after that.

## Verification

Against a throwaway Postgres and Redis on their own network. **The live database was never touched.**

```
heads      1 before the rebase, 2 after, 1 after the merge revision  (alembic, not inference)
startup    `upgrade head` on the two-head tree: FAILED, "Multiple head revisions are present"
migrate    from a database stamped b3d7c1a95e42: applies d4b83a1f6c27, then the merge
           from empty: the whole chain applies, both branches and the merge
suite      2012 passed, rebased tree with rebased pipecat on the path
baseline   1684 passed, pre-rebase tree with pre-rebase pipecat, same image
diff       no regressions — 31 failures shared, 0 fixed, 1 "new"
patch      pipecat's rebased commit is byte-identical to the archived one
```

The 31 shared failures are `test_ts_bridge` and `test_mcp_save_workflow`: the runtime image has no `typescript` package, so `ts_validator` exits 1 before and after alike. The single extra failure is `test_round_trip_preserves_all_node_spec_fields[noveum]` — a parametrization upstream added this range, failing for that same missing package.

## The second head, and why the tidy fix is the wrong one

Our HNSW migration and upstream's telephony-trunks migration both descend from `c7a1e4f93b26`. Two heads make `alembic upgrade head` fail, and `scripts/start_services_docker.sh` runs exactly that under `set -e` — so the container exits rather than serving against an unmigrated database. Loud, at least.

Re-parenting `b3d7c1a95e42` onto `d4b83a1f6c27` linearizes the graph and reads as the cleaner fix. It would have been silently wrong: our deployment's `alembic_version` is already `b3d7c1a95e42`, so alembic would have seen the database at the new head, concluded there was nothing to do, and never created the telephony trunks table. The failure would have arrived later, as a missing relation at runtime. A merge revision has both as parents, so a database stamped at either walks to the other and then to the merge. The argument is in the migration's docstring too — the next person to hit this will reach for the re-parent first.

## Notes for later

- **Nothing is deployed.** The live stack still runs pre-rebase images. Rebuilding the api image and recreating it **will apply `d4b83a1f6c27` to the live database** on startup, since migrations run from the container's entrypoint.
- **`aafcf752` changes how the Stasis app name is derived**, which our Asterisk dialplan depends on. It is backwards-compatible by design — a row with no `stasis_app_name` keeps running on `app_name` — and ours is such a row. Worth re-reading before editing that telephony configuration through the UI, which is where a `stasis_app_name` would first get written.
- **`shuwa-main` still points at the pre-rebase `26662ede`** and is now unrelated to the rebased history. It was left alone deliberately; nothing in this round needed it.
- **Push order is not optional**: pipecat, then this repository, then the workspace pin. Both need `--force-with-lease`, the history having been rewritten.
- **Upstream's own migration graph has branches** — `cdcf9f65913b` and `f2e1d0c9b8a7` sit off the main line — so a naive head count is misleading. Ask alembic.
- Upstream also landed telephony work worth reading before the next telephony change: `0474df01` (setup UX), `aca7ca23` (transfer disposition), `867445c4` (disposition filter codes from the backend).
