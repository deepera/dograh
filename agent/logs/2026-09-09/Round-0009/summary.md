# Round 0009 Summary

## Description

The fork moves to upstream `f729684e` (1.46.0) and pipecat **1.8**. Our 11 commits and our one pipecat patch replay onto it; the only new code is a second alembic merge revision, needed for the same structural reason as Round 0006. Sub version bumped to **shuwa-0.0.5**.

## Work done

- **`shuwa-current` rebased onto `f729684e`** — 22 upstream commits. Three conflicts: the Dockerfile pipecat extras (upstream's `aws-nova-sonic` plus our `anthropic`, both kept), the `pipecat` pointer, and the sentinel rename inside pipecat itself.
- **`api/alembic/versions/4d92a91182ff_…`** (new) — merge revision joining our `8295ed5886f9` to upstream's `f3a1c47b9e02`. No schema change; it exists to make the graph single-headed.
- **`api/shuwa_version.py`** — `shuwa-0.0.5`.
- **`api/services/pipecat/elevenlabs_tts.py`** — docstring corrected: pipecat 1.8 now suppresses `previous_text` for `eleven_v3_conversational` itself, so the override guards only the prefix gap that remains.
- **`main` fast-forwarded**; `archive/pre-rebase-round-0009` marks the old tip in both repositories.

### pipecat

The submodule keeps no round log, so its side is recorded here.

- **The patch is still needed**, checked before rebasing: 1.8 has no `pronunciation_dict`, no `base_resp` error surfacing, and still appends `?GroupId=` unconditionally.
- **`shuwa/minimax-japanese` rebased** from `ca89ca3c2` onto **`6ad4d4f33`** (1.8, 1018 commits). `c6cffed02` → **`c7f0929ba`**.
- **One conflict**, upstream's `_NotGiven` → `NotGiven` rename. Verified faithful by diffing the patch's added lines old against new: exactly one line differs.

## Verification

```
heads      2 after the rebase, 1 after the merge revision (alembic, not inference)
startup    `upgrade head` on the two-head tree: FAILED, "Multiple head revisions"
migrate    on a throwaway db built to the LIVE stamp 8295ed5886f9:
           → f3a1c47b9e02 → 4d92a91182ff, ending at one head
suite      2235 passed / 32 failed, against a 2040 / 32 baseline — no regressions,
           and every fork test green
build      the merged extras list installs; pipecat 1.8's new `loudness` resolves
live       ElevenLabs v3 still speaks end to end under 1.8; A/B over six runs shows
           our previous_text override causes no zero-audio contexts
patch      pipecat's rebased commit differs from the archived one by one line
```

`--sql` could not check the migration path this round: upstream's `f3a1c47b9e02` is an online-only data migration and fails in offline mode with `TypeError: 'NoneType' object is not iterable`. A real database was used instead.

## Notes for later

- **`f3a1c47b9e02` rewrites live workflow data** — `workflow_definitions.workflow_json`, `workflows.workflow_definition`, `workflow_templates.template_json`, converting `pre_call_fetch_enabled` to `pre_call_fetch_mode`. Run history is not rewritten. It ran on this deploy.
- **Expect a merge revision every time upstream adds a migration while we carry one.** Twice now, same shape. The fix is always a merge, never a re-parent, while the deployment is stamped at our side of the graph.
- **pipecat 1.8 fixed the Round 0007 `previous_text` bug** for `eleven_v3_conversational`. Our override now covers only the gap between upstream's exact-match set and our `eleven_v3` prefix rule. If upstream ever makes that a prefix test, the override can go.
- **The old image cannot test the new tree**: pipecat 1.8 added a `loudness` dependency, so the api image must be rebuilt before the suite means anything. 127 collection errors is what that looks like.
- **A zero-audio TTS context is now reported as an error** by pipecat 1.8 (`_consecutive_zero_audio_contexts`). One appeared in a live run and did not reproduce in six A/B runs — a transient ElevenLabs response, not our code, but expect to see it in logs occasionally.
