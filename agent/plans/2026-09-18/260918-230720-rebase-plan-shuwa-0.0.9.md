# Rebase plan — dograh-shuwa onto upstream/main (dograh-v1.47.0-6), target shuwa-0.0.9

This plan was produced by performing the rebase for real in a throwaway worktree (`git worktree add … -b rebase-trial-0014 shuwa-current`, rebased onto `upstream/main`, every conflict resolved, then `git worktree remove --force` and `git branch -D rebase-trial-0014`). Everything below is observed, not predicted: the three conflicts are the three that actually happened, and the resolutions are the ones that produced a tree which byte-for-byte carries our 16 commits' intent on top of upstream. The main checkout was never touched — it is still at `dfa8cd83` on `shuwa-current` with `pipecat` at `cb4e61b0b` and nothing but the untracked `agent/logs/2026-09-14/Round-0014/` in `git status`.

## Starting position

Our base is `f729684e` ("chore: bump pipecat 1.8 (#742)", dograh-v1.46.0-3), the merge-base with `upstream/main`. `upstream/main` is `17abfb5e` ("feat: enhance answer supervisor to listen even when playing initial greeting (#790)", dograh-v1.47.0-6), **28 commits** ahead of the base, touching 274 files with ~25,265 insertions and ~5,312 deletions. Our side is 16 commits (Rounds 0000–0013) carrying 89 files and ~6,941 insertions; `api/shuwa_version.py` says `shuwa-0.0.8`. The `pipecat` submodule is `deepera/pipecat` branch `shuwa-0.0.8` at `cb4e61b0b`, exactly two commits on top of upstream pipecat `6ad4d4f3` (which is what `f729684e` records). Upstream moved its pipecat pointer to `4e6abbc3` — 14 commits ahead of `6ad4d4f3`.

One correction to the standing assumption: our pipecat fork carries **two** patches, not three. There is no serializer patch of ours. `git log 6ad4d4f3..cb4e61b0b` is `c7f0929ba` (minimax) and `cb4e61b0b` (openai deferral). The 96 lines of change in `src/pipecat/serializers/asterisk.py` between the two pointers are upstream's own (`923ec5bff`), not a patch we have to carry.

## Upstream changes between the base and 1.47.0-6 that matter to us

| Upstream commit | What it changes | Impact on our patches |
|---|---|---|
| `6d1a940d` feat(turns): let external-turn STT decide the turn start, retire provisional_vad | Removes the `provisional_vad` turn-start strategy and the `provisional_vad_pause_secs` config key from `api/schemas/workflow_configurations.py`, `ui/src/types/workflow-configurations.ts` and the settings page; adds migration `c4e21b7f80a9_retire_provisional_vad_turn_start.py` | **The only textual conflict source.** Both our Round 0010 and Round 0011 edit the same `useCallback` dependency array in `ui/src/app/workflow/[workflowId]/settings/page.tsx` that this commit shortened. Two conflicts, both one line, both trivial. |
| `ae84eefb` feat: add answer supervision before pipeline kicks off, plus `23d22b95`, `55643fa6`, `9c82ceb0`, `17abfb5e` | New `api/services/pipecat/processors/answer_supervisor.py` (540 lines), `api/schemas/answer_supervisor.py`, `api/services/pipecat/speech_playback.py` (239 lines), `api/services/workflow/answer_handling.py`; deletes `VoicemailDetectionDialog.tsx` and `test_voicemail_detector.py` | No conflict. `handle_idle` now early-returns when `answer_supervisor.blocks_workflow` — read with `getattr(..., None)`, so our `UserIdleHandler` change and `api/tests/test_user_idle_prompts.py` still work unchanged. `SpeechPlaybackTracker.after_output` now counts any `OutputAudioRawFrame` with audio as delivered output, which is the frame our end-call grace period queues — needs a runtime check (see risks). |
| `fc76383c` feat: transfer call to a different agent (#776) | Rewrites `api/services/workflow/pipecat_engine.py` (+1085 lines): multi-agent runtime, `self.active_agent` replaces `self._current_node`, `_create_transition_func` gains an `agent` keyword, `_end_call` gains `speech_playback.cancel_all()`, `_transfer_coordinator.invalidate()`, `retire_agents(drain=…)` and `agent_visits`; `end_call_with_reason` becomes a thin wrapper that creates `self._shutdown_task` and awaits `_end_call`. Adds migration `3a7b91c5d402_add_transfer_agent_tool.py` | **No merge conflict, but two of our tests break.** Our Round 0010 and Round 0012 production hunks land correctly (verified by reading the merged file); the unit tests that hand-build a bare `PipecatEngine` do not. See "Semantically broken by upstream". |
| `d1164f63` feat: refactor campaign dispatcher to handle higher concurrency (#769) | `api/services/campaign/*` rewrite; adds migration `6d7b40a9c2e1_add_campaign_claim_timestamp.py` and `CAMPAIGN_PROCESSING_CLAIM_TIMEOUT_SECONDS` in `api/constants.py` | No conflict; our `api/constants.py` hunk is elsewhere in the file. Contributes the third new migration, hence the new alembic head. |
| `aec1653b` chore: bump pipecat to 1.10, `aea31094` fix: bump pipecat …, `f7d1e18b` chore: bumped pipecat submodule | Moves the `pipecat` gitlink `6ad4d4f3` → `4e6abbc3` | **Submodule conflict, and the substantive part of this rebase.** Resolving it "ours" (which is what the rebase forces) silently reverts upstream's pipecat bump. The pipecat fork must be rebased separately — see the pipecat section. |
| `bafd48d5` feat(tts): add Speechify as a Voice (TTS) provider, `5990e413`, `d72c9a21` Exotel provider | `api/services/pipecat/service_factory.py` (+244), `api/services/configuration/registry.py` (+203), `api/services/telephony/providers/exotel/*` | No conflict. Our MiniMax hunk in `create_tts_service` sits directly next to upstream's rewritten hunk at the same line numbers and merged cleanly; the merged code keeps upstream's new `_validate_runtime_service_url(base_url, "base_url")` call *and* our optional-GroupId / pronunciation-dictionary / language-boost block. `ServiceProviders.ANTHROPIC` and `ANTHROPIC_MODELS` survive intact in `registry.py`. |
| `7c278eeb` fix: ARI destination dial string in campaigns (#764) | New `api/services/telephony/providers/ari/{channel_registry,config,dial_string}.py`, rewritten `provider.py`, new `api/tests/telephony/test_ari_{dial_string,origination,bridge_cleanup}.py`, `docs/integrations/telephony/asterisk-ari.mdx` | **No code impact** — our Round 0005 (`dd3a2a6f`) is documentation only (`docs/shuwa/asterisk/deployment-latest.md`) plus round logs; we carry no ARI source. The risk is that our deployment doc is now describing an older ARI provider; re-read it against upstream's new dial-string handling before trusting it. |
| `5990e413` fix: update MinIO image registry to Quay (#772) | `docker-compose.yaml`: `minio/minio` → `quay.io/minio/minio` | No conflict (we do not carry the root compose file), but a **deployment follow-up**: `deploy/shuwa/docker-compose.yaml` in the workspace repo still says `image: minio/minio`. Docker Hub no longer receives new MinIO releases; make the same change there. |
| `9933b880` feat: expose OTEL endpoint for telemetry (#788), `0423228b` chore: silence healthcheck logs | `api/services/observability/metrics.py`, `ENABLE_PROMETHEUS_METRICS` in `api/constants.py` and `docker-compose.yaml`, new `deploy/observability/` | No impact. Optional: mirror `ENABLE_PROMETHEUS_METRICS` into `deploy/shuwa/.env` if we ever want the Grafana dashboards. |
| `d91e4f5a` chore(main): release dograh 1.47.0 (#729) | `api/pyproject.toml` version bump | Upstream's `version` on `/health` becomes 1.47.0; our `shuwa_version` field is separate and unaffected. The sidebar will read `v1.47.0 (shuwa-0.0.9)`. |
| `98b4b03a` chore: remove Twilio answering machine detection (#752) | Deletes Twilio AMD config/routes and `api/tests/telephony/twilio/test_routes.py` | No impact; we do not use Twilio. |
| `a2e8914f`/`16a98133` feat(ui): add Cartesia event announcement banner (cloud only) | New `ui/src/components/EventBanner.tsx`, `ui/src/app/layout.tsx` | No conflict. It is gated to cloud deployments; confirm it does not render on our OSS deployment during UI verification. |
| `7d78e304` fix(ui): derive session cookie Secure flag from the request | `ui/src/lib/auth/cookies.ts`, session/logout routes | No impact on our `api/config/version` route, but it touches the auth path we run behind nginx with `X-Forwarded-Proto https` — worth a login smoke after deploy. |

## The rebase: what actually happened

`git rebase upstream/main` replays all 16 commits in order and stops three times. Nothing else conflicts; every other file auto-merges, including `api/services/pipecat/run_pipeline.py`, `api/services/pipecat/service_factory.py`, `api/services/workflow/pipecat_engine.py`, `api/services/workflow/pipecat_engine_callbacks.py`, `api/services/configuration/registry.py`, `api/services/configuration/check_validity.py`, `api/schemas/workflow_configurations.py`, `ui/src/client/types.gen.ts`, `ui/src/types/workflow-configurations.ts` and `ui/src/app/workflow/[workflowId]/components/ConfigurationsDialog.tsx`. After the resolutions below, `python3 -m compileall api/` is clean and `git diff --stat upstream/main..HEAD` shows our 89 files and 6,941 insertions preserved.

### Conflict 1 — commit 6/16, `1f2c3f33` "Point the pipecat submodule at our fork" — submodule `pipecat`

`CONFLICT (submodule): Merge conflict in pipecat` / `Failed to merge submodule pipecat (not checked out)`. The three stages are base `6ad4d4f3`, ours-as-in-new-base `4e6abbc3` (upstream's bump) and theirs-as-in-our-commit `c7f0929b`. Git will not auto-resolve a gitlink. `.gitmodules` and `AGENTS.md` in the same commit merge cleanly, so only the gitlink is in conflict.

Resolution: take **our** side (`c7f0929b`) for this intermediate commit and fix the final pointer at the end of the whole operation, once the pipecat fork has been rebased. This is the only resolution that keeps the rebase moving: the later commits (Round 0012 `28f49a1b`, Round 0013 `dfa8cd83`) each move the gitlink again and, once this one is resolved our way, they replay without conflict, ending at `cb4e61b0b`.

```bash
git update-index --cacheinfo 160000,c7f0929ba01ee9fb8afd75c2988480faf7cc1499,pipecat
GIT_EDITOR=true git rebase --continue
```

The consequence to hold onto: **the finished rebase reverts upstream's pipecat bump.** `git ls-tree HEAD pipecat` comes out as `cb4e61b0b`, which descends from `6ad4d4f3`, not from `4e6abbc3`. That is correct as an intermediate state and wrong as a final one. Step 7 of the ordered procedure fixes it.

### Conflict 2 — commit 13/16, `297f651e` "[Round 0010] Keep the line open for a moment before hanging up; shuwa-0.0.6" — `ui/src/app/workflow/[workflowId]/settings/page.tsx`

One hunk, one line, at what is now line 351 in `GeneralSection`: the `useCallback` dependency array feeding `useUnsavedChanges("general", isDirty)`. Upstream (via `6d1a940d`) removed `provisionalVadPauseSecs` from the array; our commit adds `endCallDelaySecs` to the array as it stood before that removal.

```
<<<<<<< HEAD
    }, [name, workflowName, ambientNoiseConfig, maxCallDuration, maxUserIdleTimeout, smartTurnStopSecs, turnStartStrategy, turnStartMinWords, turnStopStrategy, …]);
=======
    }, [name, workflowName, ambientNoiseConfig, maxCallDuration, maxUserIdleTimeout, endCallDelaySecs, smartTurnStopSecs, turnStartStrategy, turnStartMinWords, provisionalVadPauseSecs, turnStopStrategy, …]);
>>>>>>> 297f651e
```

Resolution: take upstream's list and insert `endCallDelaySecs` after `maxUserIdleTimeout`; do not reintroduce `provisionalVadPauseSecs`. Confirmed correct by grep — the only remaining mention of `provisionalVadPauseSecs` in the file was inside the conflict marker, while `endCallDelaySecs` is genuinely declared at line 276, compared at 336, submitted at 427 and rendered at 827. Reintroducing the retired identifier would be a TypeScript compile error, so this resolution is forced, not a judgement call.

### Conflict 3 — commit 14/16, `dfd71e7b` "[Round 0011] Prompt a quiet caller a configurable number of times before hanging up; shuwa-0.0.7" — same file, same line

Identical in shape: this commit adds `userIdleMaxPrompts` to the same array, and its "theirs" side still carries `provisionalVadPauseSecs`. Resolution: keep the line as resolved in conflict 2 and insert `userIdleMaxPrompts` after `endCallDelaySecs`, again dropping `provisionalVadPauseSecs`. The final line is:

```
    }, [name, workflowName, ambientNoiseConfig, maxCallDuration, maxUserIdleTimeout, endCallDelaySecs, userIdleMaxPrompts, smartTurnStopSecs, turnStartStrategy, turnStartMinWords, turnStopStrategy, contextCompactionEnabled, normalizedCallDispositions, includeTranscriptEndTimestamps, externalPbxFieldMappings, externalPbxLeadHeaders, workflowConfigurations]);
```

Commits 15/16 (`28f49a1b`, Round 0012) and 16/16 (`dfa8cd83`, Round 0013) then apply cleanly and the rebase reports success.

## Applies cleanly but semantically broken by upstream

These are the items that a clean `git rebase` will not tell you about. All three are in our own test files; the production hunks were read against the merged upstream code and are sound.

**`api/tests/test_end_call_delay.py` — will fail with `AttributeError`.** It builds a bare engine with `PipecatEngine.__new__` and stubs only what the old `end_call_with_reason` touched. Upstream split that method: `end_call_with_reason` now creates `self._shutdown_task` (unset on a `__new__` object) and awaits `_end_call`, and `_end_call` now calls `self.speech_playback.cancel_all()`, reads `self.__dict__.get("_transfer_coordinator")`, awaits `self.retire_agents(call_status, drain=…)` and reads `self.active_agent.is_child`. Fix `_bare_engine` to also set `engine._shutdown_task = None`, `engine.speech_playback = SimpleNamespace(cancel_all=lambda *a, **k: None)`, `engine.retire_agents = AsyncMock()`, `engine.active_agent = SimpleNamespace(is_child=False)` and `engine._agent_visits = None`; the assertions themselves (`[OutputAudioRawFrame, EndFrame]`, `len(silence.audio) == rate * 2 * delay`) stay as they are, because our hunk still sits immediately before the `frame_to_push` queueing.

**`api/tests/test_end_node_transition.py` — will fail with `AttributeError`.** `_create_transition_func` now begins `agent = agent or self.active_agent`, evaluated when the factory is called, before the inner function ever runs. The test's `_engine()` sets `engine._current_node`, which no longer exists anywhere in `pipecat_engine.py` — upstream moved it to `self.active_agent.current_node`. Fix `_engine()` to set `engine.active_agent = SimpleNamespace(current_node=SimpleNamespace(is_end=False, name="最終確認"), …)` and to have the fake `set_node` mutate `engine.active_agent.current_node`. The stub `engine._queued_speech_mute_state` is now dead (the attribute is gone from the engine) and can be dropped. The production guard itself is intact and correctly placed at the top of `transition_func`, before the variable extraction.

**`api/tests/test_user_idle_prompts.py` — expected to pass unchanged.** `handle_idle` gained two early returns, for `answer_supervisor.blocks_workflow` and `transfer_in_progress`, but both are read with `getattr(self._engine, …, default)`, so the test's `SimpleNamespace` engine takes neither. Verify rather than assume.

**Semantic watch item, not a test fix: the end-call grace period and the new speech-playback tracker.** Upstream's `SpeechPlaybackTracker.after_output` treats any `OutputAudioRawFrame` carrying audio as `note_output()`, marking the innermost open speech scope as having produced output. Our grace period queues exactly such a frame. It is queued *after* `speech_playback.cancel_all()` runs at the top of `_end_call`, so `pending` and `_output_scopes` should already be empty and nothing should be mismarked — but this is inference from reading, not from running a call. Confirm on the deployment smoke that the farewell still completes and the call still hangs up about five seconds later.

**Second semantic watch item: the guard covers node transitions only.** Upstream added agent transfer (`api/services/workflow/agent_transfer.py`, `agent_handoff_context.py`) and the answer supervisor, both of which can queue speech. Our Round 0012 guard (`if self._call_disposed: … return`) sits in `_create_transition_func` and does not cover those new paths. Nothing is known to be broken; it is simply a narrower guarantee than it was when written, and worth a line in the round's summary.

**Generated artifacts drift.** Our `HealthResponse` gains three fields and `WorkflowConfigurationDefaults` gains two, but `docs/api-reference/openapi.json`, `sdk/python/src/dograh_sdk/_generated_models.py` and `sdk/typescript/src/_generated_models.ts` — all of which upstream regenerated in this window — do not know about them. We have never regenerated them (Rounds 0008/0010 edited `ui/src/client/types.gen.ts` by hand and left the rest), so this is pre-existing and consistent; do not regenerate as part of this round, since doing so would drag upstream's whole schema surface into our diff.

## Alembic: a third merge migration is required

After the rebase the graph has **two heads**, exactly as in Rounds 0006 and 0009:

- `3a7b91c5d402` (`3a7b91c5d402_add_transfer_agent_tool.py`, down `6d7b40a9c2e1`) — upstream's new head, reached through `6d7b40a9c2e1_add_campaign_claim_timestamp.py` and `c4e21b7f80a9_retire_provisional_vad_turn_start.py`, all three descending from `f3a1c47b9e02`.
- `4d92a91182ff` (`4d92a91182ff_merge_shuwa_branch_with_upstream_pre_.py`, down `('8295ed5886f9', 'f3a1c47b9e02')`) — our existing merge head.

`f3a1c47b9e02` is the branch point. Two heads make `alembic upgrade head` fail outright, and that is what `scripts/start_services_docker.sh` runs under `set -e`, so the API container would not start at all. Add a merge revision, never a re-parent — the deployment's `alembic_version` is stamped at `4d92a91182ff`, and re-parenting upstream's chain onto it would make alembic believe the database is at head and silently skip `c4e21b7f80a9`'s data migration (which strips the retired `provisional_vad` strategy and `provisional_vad_pause_secs` key from saved workflow definitions).

Create `api/alembic/versions/<newrev>_merge_shuwa_branch_with_upstream_1_47.py`, modelled on `4d92a91182ff_merge_shuwa_branch_with_upstream_pre_.py`, with `down_revision = ("4d92a91182ff", "3a7b91c5d402")`, empty `upgrade()` and `downgrade()`, and a docstring saying which two heads it joins and why. Either `alembic merge heads -m "…"` inside the venv, or hand-write it and pick a revision id; the existing two merge files were hand-written.

## Pipecat

Upstream moved its pipecat pointer from `6ad4d4f3` (which `f729684e` records, and which our fork branches from) to `4e6abbc3` — 14 commits, including a merge of upstream Pipecat v1.10.0 into the Dograh fork (`c6ea220f0`). The rebase reverts that bump, so the pipecat fork has to be rebased onto `4e6abbc3` and the gitlink re-recorded. A read-only dry run confirms both of our patches conflict:

```
$ git -C pipecat merge-tree --write-tree --name-only 4e6abbc3 cb4e61b0b
CONFLICT (content): Merge conflict in src/pipecat/services/minimax/tts.py
CONFLICT (content): Merge conflict in src/pipecat/services/openai/base_llm.py
CONFLICT (content): Merge conflict in tests/test_openai_llm_function_call_deferral.py
```

**`cb4e61b0b` ("openai: whitespace-only text does not defer a node transition") should be dropped entirely.** Upstream fixed it themselves, in `4f7aea2f2` "fix(llm): don't defer function calls on unspeakable content (#60)", and fixed it better: where we tested `chunk.choices[0].delta.content.strip()` per chunk, upstream accumulates `generated_content` across the whole completion and then applies `text_generated = has_alnum(generated_content)`, which also catches punctuation-only and markup-only output and handles speakable text split across chunks. Their `tests/test_openai_llm_function_call_deferral.py` covers whitespace, `"..."`, `"<break/>"`, a Devanagari string and the split-chunk case — a strict superset of our single test. This is the `agent/plans/2026-08-07/Round-0002/00-requirements-anthropic-llm.md` (I5) situation again: retire the patch rather than rebase it. Retiring it also means the dograh-side Round 0012 behaviour is now upstream behaviour; `api/tests/test_end_node_transition.py` (the `_call_disposed` guard) is unaffected and still ours.

**`c7f0929ba` ("minimax: optional GroupId, pronunciation dictionary, and errors that surface") must be rebased, and partly retired.** Upstream's `923ec5bff` "fix: handle Asterisk controls and MiniMax TTS failures" and `70385ad8a` "feat: record min max TTS errors" reimplemented the error-surfacing third of our commit: `4e6abbc3:src/pipecat/services/minimax/tts.py` now yields an `ErrorFrame` with `category=classify_http_status_code(response.status)` on a non-200, and recovers a rejection that arrives as HTTP 200 with `base_resp` via `_trailing_base_resp_error(buffer)`. Keep upstream's versions of both; drop our `_describe_empty_response` helper and the two error hunks it feeds. What upstream still does **not** have, and what we must carry forward:

- the optional GroupId — `4e6abbc3` still has the unconditional `self._base_url = f"{base_url}?GroupId={group_id}"` at line 399, which the international endpoint rejects with "1004 token not match group";
- `pronunciation_dict` — no mention anywhere in upstream's `minimax/tts.py`; the settings field, its inclusion in the default settings, and the `{"tone": [...]}` payload key are all still ours.

`language_boost` is already upstream (settings field at line 115, payload at line 484), so our api-side `normalize_language_boost` keeps working without a pipecat patch.

Outline of that rebase (**do not perform it as part of reading this plan**; it is step 6 of the procedure):

1. `git -C pipecat fetch upstream` (already present locally: `4e6abbc3` resolves).
2. `git -C pipecat checkout -b shuwa-0.0.9 shuwa-0.0.8` — the branch rename convention: the branch is named for the dograh-shuwa version of the round that last changed pipecat, so a round that changes pipecat renames it to its own version. Round 0014 changes pipecat, so `shuwa-0.0.8` becomes `shuwa-0.0.9`, locally and on `origin`.
3. `git -C pipecat rebase --onto 4e6abbc3 6ad4d4f3 shuwa-0.0.9`.
4. At `cb4e61b0b`: `git rebase --skip`. Record the reason in the round summary — upstream `4f7aea2f2` supersedes it.
5. At `c7f0929ba`: resolve `src/pipecat/services/minimax/tts.py` by keeping upstream's error handling (`classify_http_status_code`, `_trailing_base_resp_error`) and re-applying only the GroupId conditional and the `pronunciation_dict` settings field, default entry and payload key. Reword the commit message to drop the error-surfacing paragraph. The test file conflict disappears once `cb4e61b0b` is skipped.
6. Update `.gitmodules` in dograh-shuwa: `branch = shuwa-0.0.9`.
7. **Push `shuwa-0.0.9` to `origin` (the pipecat fork) before committing the new gitlink in dograh-shuwa**, or a fresh recursive clone fails with `reference is not a tree`. Never push to the submodule's `upstream` (push URL is `DISABLE`).
8. Re-record the gitlink: `git -C pipecat checkout shuwa-0.0.9 && git add pipecat` in dograh-shuwa, so `git ls-tree HEAD pipecat` is the new commit and no longer a descendant of `6ad4d4f3`.
9. Delete the old `shuwa-0.0.8` branch locally and on `origin` only after the workspace superproject pin has been bumped and verified.

Also note from `4e6abbc3:pyproject.toml`: the `anthropic` extra we add in `api/Dockerfile` still exists (widened to `anthropic>=0.49.0,<2`), `soundfile` became an empty extra (still a valid name, still installable), `lmnt` was removed (we never listed it) and `speechmatics` switched packages. Our Dockerfile's only delta from upstream's extras list remains the single `anthropic,` insertion, so no change is needed there.

## Ordered steps for the real rebase

1. In the main checkout, confirm `shuwa-current` is at `dfa8cd83`, the tree is clean apart from the untracked Round-0014 directory, and `git fetch upstream` is current (`upstream/main` = `17abfb5e`). Tag the pre-rebase state: `git branch archive/pre-rebase-round-0014 shuwa-current`, matching the existing `archive/pre-rebase-round-{0001,0006,0009}` convention.
2. `git rebase upstream/main` on `shuwa-current`.
3. At commit 6/16 resolve the submodule conflict with `git update-index --cacheinfo 160000,c7f0929ba01ee9fb8afd75c2988480faf7cc1499,pipecat`, then `git rebase --continue`.
4. At commits 13/16 and 14/16 resolve the single-line dependency-array conflict in `ui/src/app/workflow/[workflowId]/settings/page.tsx` as given above, then `git rebase --continue`. The rebase finishes after 16/16.
5. Fix the two broken test files (`api/tests/test_end_call_delay.py`, `api/tests/test_end_node_transition.py`) as described, and add the merge migration with `down_revision = ("4d92a91182ff", "3a7b91c5d402")`.
6. Do the pipecat rebase (section above), push `shuwa-0.0.9` to the pipecat fork, update `.gitmodules` to `branch = shuwa-0.0.9`.
7. Re-record the `pipecat` gitlink at the rebased tip, so upstream's bump is no longer reverted. **Verify:** `git merge-base --is-ancestor 4e6abbc3 $(git -C pipecat rev-parse HEAD)` must succeed.
8. Bump `api/shuwa_version.py` to `SHUWA_VERSION = "shuwa-0.0.9"` — this round changes what is deployed, so it is the round that bumps.
9. Write `agent/logs/2026-09-14/Round-0014/session.md` and `summary.md` (the untracked directory already exists), commit locally as `[Round 0014] Rebase onto upstream 1.47 and pipecat 1.10; retire the openai deferral patch; shuwa-0.0.9`, and open `agent/logs/<today>/Round-0015/` with an empty `session.md`. Do not push unless asked.
10. Only after the fork commit exists and both it and the pipecat commit are pushed: bump the `dograh-shuwa` submodule pin in the workspace superproject, and re-check it with `git ls-tree HEAD dograh-shuwa` against `git -C dograh-shuwa rev-parse HEAD` plus `git ls-remote`.
11. Deployment follow-up in the workspace repo, separate from this round: `deploy/shuwa/docker-compose.yaml` still pulls `minio/minio`; upstream moved to `quay.io/minio/minio`.

## Verification after the real rebase

- **Backend unit tests.** `source venv/bin/activate && set -a && source api/.env.test && set +a && python -m pytest api/tests/` — the full suite, because upstream added roughly 30 new test files (agent transfer, answer supervisor, campaign capacity, observability metrics) and a partial run would not catch a merge that broke one of them. Note: there is no `venv/` and no `api/.env.test` in the current checkout, so the environment has to be created first (`scripts/setup_requirements.sh`, which upstream also changed in this window).
- **Our own tests specifically**, all eight: `python -m pytest api/tests/test_shuwa_version.py api/tests/test_anthropic_llm_provider.py api/tests/test_minimax_japanese.py api/tests/test_elevenlabs_v3_transport.py api/tests/test_knowledge_base_vector_index.py api/tests/test_end_call_delay.py api/tests/test_end_node_transition.py api/tests/test_user_idle_prompts.py`. Expect `test_end_call_delay` and `test_end_node_transition` to fail before the fixes in step 5 and to pass after; expect the other six to pass unchanged. `test_shuwa_version.py` must be run *after* the version bump — it asserts the `shuwa-<major>.<minor>.<patch>` shape and that `/health` exposes it.
- **Pipecat's own tests for the patch we keep**, inside the submodule: `python -m pytest tests/` filtered to the minimax service, plus `tests/test_openai_llm_function_call_deferral.py` to confirm upstream's superseding fix passes on the rebased branch with our patch dropped.
- **Alembic has exactly one head.** `alembic -c api/alembic.ini heads` (or `python -m alembic heads` with `api/.env` sourced) must print one revision — the new merge revision. Then `alembic upgrade head` against the test database and, separately, `alembic history --verbose | head` to confirm the merge revision has both parents. A second head here means the API container will not start.
- **UI build.** `cd ui && npm ci && npm run build` (upstream bumped `ui/package.json` in this window, so `npm ci` not `npm install`), plus `npx tsc --noEmit` if the build does not already type-check. The dependency-array resolutions are the thing being checked: a stale `provisionalVadPauseSecs` would surface here as a TS2304. Also run `npm test` for `ui/src/lib/version.test.ts` and upstream's new route tests.
- **Image build, off the live stack.** `cd deploy/shuwa && make build-api && make build-ui` — `check-src` will fail if the `pipecat` submodule is not at the commit the branch records, which is exactly the mistake step 7 guards against, so let it run. Confirm afterwards that `/health` reports `shuwa_version: shuwa-0.0.9`, a `shuwa_commit` without a `-dirty` suffix, and a `pipecat_commit` matching the rebased tip; `unknown` means the build did not go through the Makefile.
- **Deployment smoke — describe only, do not run as part of planning.** After `make up`: `curl -s http://localhost:8000/api/v1/health | python3 -m json.tool` (expect `status: ok`, `version: 1.47.0`, `shuwa_version: shuwa-0.0.9`, `signup_enabled: false`, `turn_enabled: true`, `backend_api_endpoint: https://dograh.chiachair.com`); `curl -s -o /dev/null -w '%{http_code}\n' https://dograh.chiachair.com/api/v1/health` → 200; `https://dograh.chiachair.com/api/v1/auth/signup` → 403; log in through the UI and check the sidebar reads `v1.47.0 (shuwa-0.0.9)` and Platform Settings shows both commits; open a workflow's Settings and confirm the end-call delay and user-idle-prompt fields render and save. Then a real call: place one through the AICall Client at `https://shuwa.chiachair.com/call/` so Asterisk originates a `999`-prefixed channel into the Stasis app, and check that the agent answers, that a node transition mid-call still speaks, that the farewell is not cut off and the line drops about five seconds after it, and that a deliberate silence produces the configured number of "are you still there?" prompts before the goodbye. Recreate `api` after any `.env` change, and hard-refresh the browser — the UI caches the resolved API base URL.

## Risks

**The pipecat pointer regression is the one that can ship silently.** A finished, conflict-free rebase leaves `pipecat` at `cb4e61b0b`, which predates upstream's v1.10.0 merge. Nothing warns. The api image installs pipecat from the working tree, so the build would succeed and produce an image running a pipecat that upstream's 1.47 api code was never tested against — most immediately, upstream's `api/services/pipecat/realtime/openai_live.py` (273 new lines) imports `pipecat.services.openai.live`, which exists only from `4e6abbc3`. Step 7's `git merge-base --is-ancestor` check is the guard; run it before building anything.

**Two of our tests fail for reasons that look like the rebase went wrong but did not.** `test_end_call_delay` and `test_end_node_transition` break on upstream's multi-agent refactor of `PipecatEngine`, not on a bad merge. The temptation when a test fails right after a rebase is to suspect the resolution; here the resolutions are fine and the test fixtures are stale. Fix the fixtures, do not weaken the assertions.

**Alembic's two heads stop the container, not the test suite.** The failure mode is `alembic upgrade head` erroring under `set -e` in `scripts/start_services_docker.sh`, so the api container never starts and the symptom is a dead deployment rather than a red test. Check `alembic heads` before `make up`, not after.

**The end-call grace period interacts with new upstream machinery that did not exist when it was written.** `speech_playback.cancel_all()` now runs at the top of `_end_call`, `retire_agents(drain=True)` is awaited before the terminal frame (introducing its own delay), and `SpeechPlaybackTracker` now counts raw output audio frames. The five-second silence may end up redundant, doubled, or attributed to a playback scope. Nothing in the static reading says it breaks; only a real call will tell you. This is the highest-value item on the smoke list.

**Our `_call_disposed` transition guard is narrower than it was.** Upstream added agent transfer and answer-supervisor paths that can queue speech and are not covered by the guard in `_create_transition_func`. We do not use agent transfer today, so this is latent rather than live, but it should be written down so the next person does not assume the guarantee is complete.

**The MiniMax patch is being partially retired mid-rebase, which is the easiest place to lose a behaviour.** Three distinct changes were in one commit; two-thirds of it is superseded and one-third is not. Dropping the wrong hunk brings back "1004 token not match group" on the international endpoint, or silently loses the pronunciation dictionary and the Japanese counter readings it exists to correct. After the pipecat rebase, diff the rebased `minimax/tts.py` against `4e6abbc3:src/pipecat/services/minimax/tts.py` and check that exactly two things differ: the conditional `?GroupId=` and the `pronunciation_dict` field with its payload key. `api/tests/test_minimax_japanese.py` covers the api-side parsing but not the pipecat-side payload.

**Upstream's ARI provider changed underneath a document we treat as authoritative.** `docs/shuwa/asterisk/deployment-latest.md` describes the ARI setup as of Round 0005; upstream has since added `channel_registry.py`, `config.py` and `dial_string.py` and changed how destinations are dialled. Our simulated `_999X.` path and extension 8000 mapping are dialplan-side and should be unaffected, but the doc may now be wrong in its details, and a wrong deployment doc is worse than none. Re-read it against `docs/integrations/telephony/asterisk-ari.mdx` before the next Asterisk change.

**The workspace superproject pin can be left dangling.** `dograh-shuwa` is a submodule of `shuwa-aicall-workspace`, and this round rewrites 16 commits — every recorded SHA changes. The superproject must be re-pinned, and the pipecat commit must be on `origin` before the dograh-shuwa commit that records it, which must itself be on `origin` before the superproject commit that records *it*. Get the order wrong and the failure appears only when someone clones.

**Scope.** This is 28 upstream commits with ~25k insertions, including two feature areas (agent transfer, answer supervision) that rewrite the engine we patch in three places. Three textual conflicts is a pleasant surprise, not evidence that the merge is semantically safe. Budget the verification, not the rebase.
