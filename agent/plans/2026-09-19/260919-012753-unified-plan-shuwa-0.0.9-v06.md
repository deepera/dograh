LOCKED 2026-09-19 01:27 UTC — the lock rests on five independent reads of this plan, the last two of
which changed no fact, no conflict resolution, no decision and no step ordering, and on iteration 5
re-deriving from the repository every claim the v05 fixes introduced: the merged-tree oracle hash and
its two-path conflict set, the engine line numbers and the exact hit counts each `grep` check asserts,
the two settings-page identifiers at merged 276–277, the sixteen `pipecat_test_utils` importers,
`ui/Dockerfile`'s `npm run build` with no `ignoreBuildErrors` (so `make build-ui` really is the
type-check), the `deploy/shuwa` Makefile (so splitting `make build` around the `pg_dump` changes
nothing but the dump's position, and neither build target touches the live stack),
`git -C pipecat rev-parse --git-path` returning an absolute path (so §6's step zero works from any
cwd), and `HealthResponse` gaining no upstream field in this window (so §5's "exactly four keys may
differ" cannot fire falsely).

# Unified plan — rebase with refactor: dograh-shuwa onto upstream 1.47.0, target shuwa-0.0.9 (Round 0014) — v06

This is the single executable plan for Round 0014. It supersedes
`agent/plans/2026-09-19/260919-011210-unified-plan-shuwa-0.0.9-v05.md` (review iteration 4), which
superseded v04 (`…-005043-…`, review iteration 3), which superseded v03 (`…-001257-…`, review
iteration 2), which superseded v02 (`…-235127-…`, review iteration 1), which superseded v01
(`…-233120-…`), which merged the rebase plan
(`…-230720-rebase-plan-shuwa-0.0.9.md`) and the refactor plan
(`…-230800-refactor-plan-shuwa-0.0.9.md`) after the two cross-reviews in `agent/reviews/2026-09-18/`.
v06 applies **review iteration 5, the confirmation read**, and is the **locked** version (see §9,
*Revision history*). Read this file, not v01–v05.

**Status: LOCKED.** Iteration 5 read this file end to end as the executing agent and re-derived from
the repository everything it doubted, with particular attention to v05's six fixes and to internal
consistency after five revisions. **All six v05 fixes are correct and none introduced a new error**:
the three `--exclude-dir=__pycache__` additions land on exactly the three recursive `grep`s that
needed them; the `pg_dump` now sits between the image builds and the recreate, which is safe because
`build-api` and `build-ui` are pure `docker build` targets that never touch the running stack; the
pipecat reword recipe (message file → `GIT_EDITOR=true … --continue` → `commit --amend -F` **after**
the `--skip` has finished the rebase) is the only sequence that works without a TTY, and the supplied
message really is free of the string check (b) greps for; the step-7 identifier grep names two
constants the merged file genuinely declares at 276–277; the "sixteen" count is right; and §6's
submodule rebase-state test works from any directory because `git -C pipecat rev-parse --git-path`
returns an absolute path. **No fact, no conflict resolution, no decision, no step ordering and no
check semantics changed in v06.** What v06 adds is six clarity corrections that cannot change what the
plan produces — the largest of them supplies a `git add` that step 15 never spelled out (git refuses
to continue without it, so it could only ever stop the round loudly) and removes the one place the
plan offered two branches, step 20's "amend or follow-up commit" (`AGENTS.md` forbids amending, and an
amend after the build would strand the `SHUWA_COMMIT` baked into the image). They are listed in §9.

**No decision is open.** U-1, U-2 and U-3 were all answered by the user before v03 was written; every
step below has exactly one branch.

Everything asserted below was verified read-only in this checkout while writing v02 and re-verified
while writing v03, v04, v05 and v06: no code, no submodule checkout, no build, no deployment was
touched. Two oracles are used throughout:

- **the merged-tree oracle** — `git merge-tree --write-tree upstream/main shuwa-current` → tree
  `e23882ce8fa0d01419d4bc86ed418922203eefd5`, which gives the resolved content of every
  auto-merging file before the rebase is run; and
- **the replay oracle** — a commit-by-commit simulation of the actual rebase using
  `git merge-tree --write-tree --merge-base=<commit^> <accumulated> <commit>` plus `git commit-tree`
  against a scratch `GIT_INDEX_FILE`. No worktree, no checkout, no ref written. **Re-run
  independently for v03, v04 and v05** and reproduced exactly every time: three stops, at commits
  6/16, 13/16 and 14/16, a
  final `git diff --shortstat upstream/main` of `89 files changed, 6941 insertions(+), 38 deletions(-)`,
  a final gitlink of `cb4e61b0b`, and seven key blobs — `api/services/workflow/pipecat_engine.py`,
  `api/services/pipecat/run_pipeline.py`, `api/routes/main.py`,
  `api/services/configuration/registry.py`, `api/services/pipecat/service_factory.py`,
  `ui/src/client/types.gen.ts` and `ui/src/app/workflow/[workflowId]/components/ConfigurationsDialog.tsx`
  — **byte-identical** to the merged-tree oracle's. Where this plan quotes a line number "in the merged
  tree", it is a line number in the file the executing agent will actually have after step 6.

v04's and v05's independent replays additionally confirmed that the replayed tree and the
merged-tree oracle's tree differ **only** in the two conflicted paths (`pipecat`, the settings page),
so every other line number quoted from `e23882ce` is a line number in the post-rebase file; that
`api/db/models.py`, `api/constants.py` and `api/db/knowledge_base_client.py` are byte-identical
between the two oracles, which is what makes step 13b's restore provable; and (v05) that none of the
sixteen commits is a merge and none replays to an unchanged tree, so `git rebase` can drop none of
them as empty (F-52).

Read this plan top to bottom before starting. Section 4 is the procedure; nothing in sections 0–3 is
optional context, because several steps exist only because of a fact in §2.

## 0. Prerequisites: tools, network and the state of this host

Collected in one place because v01–v03 scattered them and stated only one ("the uv install needs
network"). Everything below was checked on this host on 2026-09-19.

**Present and used:** `git` 2.43.0, `python3` / `python3.12` (3.12.3, `venv` works), `docker`,
`pg_isready`, `curl`, `node` v25.8.0 + `npm`, `psql` inside the `shuwa-postgres-1` and `aca-test-db-1`
containers, `pg_dump` inside `shuwa-postgres-1` (verified by taking a schema-only dump and discarding
it).

**Absent — do not write a check that assumes them:** `uv` (the setup script curl-installs it into
`$HOME/.local/bin`, and that does **not** persist onto the shell's `PATH` after the script exits),
`redis-cli` (F-43), `ruff` (so nothing this round runs a linter — see step 13), `alembic` and `pytest`
until the venv exists, and **`jq`** (every JSON extraction in this plan must be `python3`).

**`grep` is GNU grep 3.11, and every recursive check in this plan therefore carries
`--exclude-dir=__pycache__`** (F-50). Step 7 runs `python3 -m compileall -q api/`, and a `.pyc` holds
every attribute name and every string literal of the module it was compiled from, so a stale one
matches the very pattern a later step is proving absent from the source. GNU grep answers
`grep: <path>.pyc: binary file matches` and exits 0 — a correct tree reads as a failure. (Some shells
front `grep` with a wrapper that passes `-I` and honours `.gitignore`, which hides the problem; do not
rely on that, the plan's commands must be right under plain `grep`.)

**Two live-system reads need whatever approval this session's sandbox asks for**: step 3b's
`docker exec aca-test-db-1 psql …` (the exposed-agent enumeration) and the `shuwa-postgres-1` queries
behind F-14/F-40. They are reads of production and may be refused without an explicit permission
grant; ask for it rather than skipping the enumeration, because §5's acceptance set comes from it.

**Python version.** `api/pyproject.toml` says `requires-python = ">=3.13,<3.14"` and `api/Dockerfile`
builds on `python:3.13-slim`, but `scripts/setup_requirements.sh` explicitly accepts 3.12 or 3.13 and
nothing installs `api/pyproject.toml` as a package (it installs `-r api/requirements.txt`). 3.12 is
therefore the sanctioned path here and the only one available. Consequence for step 17's triage: a
failure that is specific to 3.12 is not rebase damage.

**Node version.** `.nvmrc` pins **v24.11.1**; the only interpreter installed is **v25.8.0** and nvm
carries no v24. See §5, *UI*, for what that changes.

**Network access needed, by step:**

| Step | Host | For |
|---|---|---|
| 1 | `github.com` (HTTPS) | `git fetch upstream` in this repository **and in `pipecat`** — the second is load-bearing, see F-44 |
| 3b | `dograh.chiachair.com` (HTTPS) | the pre-rebase regression baseline |
| 16 | `astral.sh` (HTTPS) | the `uv` installer the setup script curl-pipes |
| 16 | `pypi.org` / `files.pythonhosted.org` | every wheel in `api/requirements.txt`, `api/requirements.dev.txt` and `pipecat[…]` |
| 16 | Docker Hub | `pgvector/pgvector:pg17`, `redis:7` (and `quay.io` if the optional MinIO container is started) |
| 20 | Docker Hub / ghcr.io | `python:3.13-slim`, `node:*` and `ghcr.io/astral-sh/uv` for the api and ui image builds |
| §5 UI | `registry.npmjs.org` | `npm ci` |
| 21 | `github.com` (SSH, `deepera/*`) | the gated pushes only — confirmed reachable (`git ls-remote` works for both forks) |

Nothing else needs the network. Steps 2, 4–15 and 17–19 are entirely local once step 1's two fetches
have run.

## 1. Goal and scope

**Goal.** Move `dograh-shuwa` from upstream dograh-v1.46.0-3 (`f729684e`) to dograh-v1.47.0-6
(`17abfb5e`), move the `pipecat` fork from upstream pipecat 1.8 (`6ad4d4f3`) to pipecat 1.10
(`4e6abbc3`), repair the one fork hunk that upstream's multi-agent refactor silently broke, retire the
pipecat patch upstream has superseded, **drop the knowledge-base patch we no longer need**, and ship
the result as `shuwa-0.0.9`. The round bumps the version because it changes what is deployed, which is
what `AGENTS.md` (*The fork's version*) requires.

**What ships in shuwa-0.0.9.** The 16 replayed fork commits (Rounds 0000–0013) on top of `17abfb5e`;
the two settings-page conflict resolutions; the grace-period hunk rewritten to queue on
`self.call_worker` (a correctness repair, not a conflict resolution — §2 F-4); the transition guard
expressed as `self.is_call_disposed()` (C3); one new fork-owned module
`api/services/workflow/call_ending.py` holding `CallEndingPolicy` (C1), with the engine, `run_pipeline`
and the affected test moved onto it; **the removal of the Round 0004 knowledge-base HNSW patch's code,
model change and test, keeping its three migration files** (D-18, step 13b); a third alembic merge
revision joining `4d92a91182ff` and `3a7b91c5d402`; the `pipecat` fork rebased onto `4e6abbc3`
carrying **one** commit with **three** deltas, on the new **stable** branch `shuwa-main`, with
`.gitmodules` and the gitlink updated; `AGENTS.md` amended twice — the pipecat-submodule section for
the retired rename convention (D-19) and a new *Deliberate divergences from upstream defaults* section
recording the ElevenLabs `stability` default (D-20); the `anthropic` extra added to
`scripts/setup_requirements.sh` and `.ps1` (S1); `SHUWA_VERSION = "shuwa-0.0.9"`; the Round 0014 log,
this plan and the two reviews.

**What is deferred, and to which named follow-up round.** FR-1 regenerate
`docs/api-reference/openapi.json` and `ui/src/client/types.gen.ts` (P3). FR-2 delete the duplicate End
Call Delay control from `ConfigurationsDialog.tsx` (P4). FR-3 move `docs/shuwa/**` out of the Mintlify
tree and re-read the Asterisk deployment doc against upstream's new ARI provider (P5 + the staleness
task). FR-4 `./scripts/format.sh` for the import-order drift (S2) — **skipped this round entirely**,
not merely deferred, see §3 D-11. FR-5 Anthropic thinking as configuration (S3) and the ElevenLabs
`run_tts` prune (S4). FR-6 restore happy-path coverage of `_create_transition_func` on upstream's
`run_engine_test_pipeline`, plus UI component tests for the two call-ending fields (D3) and the
`reasoning_effort` plumbing test (D4). FR-7 end the call on `BotStoppedSpeakingFrame` with the grace
period as a ceiling (C2), gated on this round's real-call smoke. FR-8 vary the repeated idle prompt
(C4). FR-11 commit the test-environment recipe. **FR-9 and FR-10 are retired, not deferred** — U-1 is
taken in this round and the knowledge-base patch is removed rather than offered upstream.
Workspace-repo follow-ups (not this repository, not this round):
`deploy/shuwa/docker-compose.yaml` MinIO image, and the superproject pin.

**Out of scope by construction.** No push of any kind. `AGENTS.md` (*Git Workflow*) says "Do not push
unless explicitly asked", and the standing instruction for autonomous rounds is stricter still. Every
push this round would otherwise want — the rebased `pipecat` branch, the force-updated `shuwa-current`,
the archive branches, the superproject pin — is listed in §4 step 21 as a gated sequence to be run only
on the user's explicit instruction, in a fixed order. **What is done now:** every local branch, commit,
rename and edit, including both `archive/pre-rebase-round-0014` refs. **What waits for the user's
push:** all five remote operations in step 21. Until they happen the local tree is correct and the
*pushed* state is inconsistent — §7 R-8 says exactly what that means.

## 2. Verified facts the plan rests on

**F-1 — Starting position.** `shuwa-current` is at `dfa8cd83`, 16 commits ahead of the merge-base
`f729684e` and 28 behind `upstream/main` = `17abfb5e` ("feat: enhance answer supervisor…"). Working
tree carries only untracked `agent/logs/2026-09-14/Round-0014/`, `agent/plans/2026-09-18/`,
`agent/plans/2026-09-19/` and `agent/reviews/2026-09-18/`. `api/shuwa_version.py:24` says
`SHUWA_VERSION = "shuwa-0.0.8"`. Evidence: `git rev-parse HEAD`,
`git rev-list --count upstream/main..HEAD` = 16, `git rev-list --count HEAD..upstream/main` = 28,
`git status --porcelain`. Re-verified for v03.

**F-2 — The pipecat fork carries two patches, not three.** `git -C pipecat log --oneline 6ad4d4f3..cb4e61b0b`
is exactly `c7f0929ba` (minimax) and `cb4e61b0b` (openai deferral); `git diff --stat 6ad4d4f3 cb4e61b0b`
is 3 files, +73/−3, touching `services/minimax/tts.py`, `services/openai/base_llm.py` and
`tests/test_openai_llm_function_call_deferral.py` — no serializer. The 96 lines of
`serializers/asterisk.py` movement people remembered as ours are upstream's `923ec5bff`
("fix: handle Asterisk controls and MiniMax TTS failures"). Re-verified for v03.

**F-3 — Exactly two textual conflict sources in the merge view.** `git merge-tree --write-tree --name-only upstream/main shuwa-current`
reports the `pipecat` gitlink and `ui/src/app/workflow/[workflowId]/settings/page.tsx`, nothing else.
Merged conflict block read at `e23882ce:ui/src/app/workflow/[workflowId]/settings/page.tsx` lines 351–357.

**F-4 — The Round 0010 grace-period hunk merges cleanly onto an attribute that no longer exists. This
is the single most important fact in the plan.** In the merged tree,
`api/services/workflow/pipecat_engine.py:1384` is `await self.task.queue_frame(OutputAudioRawFrame(...))`,
while the terminal frame nineteen lines later at 1403 is `await self.call_worker.queue_frame(frame_to_push)`.
Upstream 1.47 has no `self.task`, no `task` property and no `set_task`: the constructor assigns
`self._call_worker = task` (merged line 145), the read accessor is a `call_worker` property at 279–290
reading `self.__dict__.get("_call_worker")`, and it has a real setter at 292–302 (the *only* `.setter`
in the whole 2,059-line file). So the first graceful hang-up of every call raises `AttributeError`
inside `_end_call`. Git merges it silently because our hunk is an insertion into a region upstream did
not delete. **The rebase plan was wrong where it said "our Round 0010 and Round 0012 production hunks
land correctly"; the refactor plan §2.5 called it correctly in advance, and both reviews confirmed it.
This plan treats it as a blocking production repair, not a test problem.**

**F-5 — `retire_agents(drain=True)` is a no-op on our calls, so it neither delays teardown nor replaces
the grace period.** Merged `retire_agents` (def at line 1879) builds
`[self.active_agent, self.pending_agent, *self.__dict__.get("_retired_agents", [])]` and then
`for agent in agents: if agent is None or not agent.is_child: continue`, and `AgentRuntime.is_child`
defaults to `False` (`upstream/main:api/services/workflow/agent_runtime.py:85`). We run single-agent
calls. **The rebase plan's "introducing its own delay" and its worry that the five-second silence "may
end up redundant, doubled" are both wrong; the refactor plan is right and both reviews confirmed it.**

**F-6 — Nothing upstream added swallows the queued silence; only the timing is unproven.**
`SpeechPlaybackTracker.cancel_all` (merged `api/services/pipecat/speech_playback.py:129–143`) clears
`_output_scopes`, and it is the second statement of `_end_call` (merged line 1273). `after_output`
calls `note_output()` on an `OutputAudioRawFrame` with audio, and `note_output` is a no-op on an empty
scope list (`speech = self.pending.get(self._output_scopes[-1]) if self._output_scopes else None`).
`_mute_pipeline` is read only by `should_mute_user` (**merged `pipecat_engine.py:1522`, reading the
flag at 1542** — v02 said 1508, which is a blank line; corrected in v03), whose docstring and body mute
the **caller's input** via `CallbackUserMuteStrategy`, never the bot's output; `git grep _mute_pipeline upstream/main -- api`
finds no other non-test reader. What remains genuinely unverifiable by reading is whether the farewell
still finishes before the silence starts — a real call decides that, not a diff.

**F-7 — `_end_call`'s ordering at 1.47, which fixes where our hunk belongs.** Merged `_end_call` runs:
disposal guard (1268) → `self._call_disposed = True` (1272) → `self.speech_playback.cancel_all()` (1273)
→ `self._mute_pipeline = True` (1276) → `coordinator.invalidate(call_status)` (1280–1282) → disposition
stamping and final extraction (1286–1348) → `await self.retire_agents(call_status, drain=not abort_immediately)` (1355)
→ `agent_visits` stamp (1361–1362) → build `frame_to_push` (1364–1368) → **our hunk** (1370–1386) →
`logger.debug(... queueing frame ...)` (1398–1402) → `await self.call_worker.queue_frame(frame_to_push)` (1403).
The merge already put our hunk in the right place; only the sink name is wrong.

**F-8 — `end_call_with_reason` now needs `_shutdown_task`.** Merged lines 1247–1255:
`if self._shutdown_task is None: self._shutdown_task = asyncio.create_task(self._end_call(...), name="call-shutdown")`
then `await asyncio.shield(self._shutdown_task)`. A `PipecatEngine.__new__` object has no
`_shutdown_task`, so `api/tests/test_end_call_delay.py` fails on the first line of the method it is
testing.

**F-9 — `active_agent` is a read-only property; the rebase plan's fixture recipe does not compile.**
Merged engine has `@property def active_agent` at 269–272 returning `self._active_agent` (a plain
attribute read, not `__dict__.get`, so the fixture must set it) and **no** `@active_agent.setter`
anywhere in the file (`grep -n '\.setter'` returns exactly one hit, line 292, `@call_worker.setter`).
`engine.active_agent = SimpleNamespace(...)`, which the rebase plan prescribed twice, raises
`AttributeError: property 'active_agent' of 'PipecatEngine' object has no setter`. Fixtures must assign
`engine._active_agent`.

**F-10 — Upstream ships the fixture helpers this calls for.** `api/tests/pipecat_test_utils.py` in the
merged tree exports `run_engine_test_pipeline(task, engine, transport, *, on_ready=None, timeout=10.0)`
(line 19) and `stub_agent_runtime(*, queue_frame=None, llm=None, tts=None, visit_id="visit-test") -> AgentRuntime`
(line 77), whose docstring reads "a stub that only sets `task` never sees the frames it is asserting
on. Assign the result to the stub's `_active_agent`." That is our exact failure mode, described by
upstream, with the fix supplied. **Sixteen** other merged files already import from it —
`api/tests/conftest.py` plus fifteen `api/tests/test_*.py` — with
`from api.tests.pipecat_test_utils import …`, which is the import form to copy. (v03 said "twenty";
`git grep -l pipecat_test_utils e23882ce -- api` returns 16.)

**F-11 — Only the disposed case of `test_end_node_transition.py` survives cheaply.** Merged
`_create_transition_func` (def at 397) opens `agent = agent or self.active_agent` (407), evaluated when
the factory is *called*; the guard is the first statement of the inner `transition_func` (417–425) and
returns before anything else. The happy path below it now calls
`self._perform_variable_extraction_if_needed(self.active_agent.current_node, ...)` (429–432),
`self.queue_text_message(transition_speech, mute_user=True)` (448),
`self.set_node(transition_to_node, origin_visit_id=agent.visit_id)` (453),
`agent.workflow.nodes[transition_to_node].is_end` (455),
`self.speech_playback.expect_response(source=agent.llm)` (458), `self._mute_pipeline = True` (461) and
`closing_speech.wait()` (470). Our current test's `engine._current_node` no longer exists anywhere in
the merged engine, and its `engine.task.queue_frame.assert_awaited_once()  # the farewell speech` no
longer describes the mechanism at all.

**F-12 — `test_user_idle_prompts.py` passes unchanged.** Merged `pipecat_engine_callbacks.py` keeps
`self._max_prompts = max(1, int(max_prompts))` (41), `self._retry_count += 1` (58) and
`create_user_idle_handler(engine, max_prompts=1)` (79–83); the two new early returns read
`supervisor.blocks_workflow` behind a `getattr(..., None)` (49–51) and
`getattr(self._engine, "transfer_in_progress", False)` (52), and the test's engine is a bare
`SimpleNamespace`, so both defaults apply.

**F-13 — Exactly two alembic heads after the merge.** Parsing all 103 revision files out of tree
`e23882ce` with `ast` (resolving `4d8e9b2a3c5f`'s multi-line tuple `down_revision`, which a single-line
regex misses and which is why a naive count reports four) gives heads `3a7b91c5d402` and `4d92a91182ff`.
`3a7b91c5d402` (add transfer agent tool) has `down_revision = "6d7b40a9c2e1"`; `4d92a91182ff` has
`down_revision = ("8295ed5886f9", "f3a1c47b9e02")`. Two heads make `alembic upgrade head` fail outright,
and that is what `scripts/start_services_docker.sh:30` runs under `set -e`, so the api container would
not start. Re-verified for v03 by re-running the parse.

**F-14 — The merge must be a merge, never a re-parent.** The deployment's `alembic_version` is stamped
at `4d92a91182ff` — **verified live again for v03**:
`docker exec shuwa-postgres-1 psql -U postgres -d postgres -tAc "select version_num from alembic_version;"`
→ `4d92a91182ff`. (Note the production database is named `postgres`, not `dograh`; see F-30.)
Re-parenting upstream's chain onto it would make alembic believe the database is at head and silently
skip `c4e21b7f80a9`, whose data migration strips the retired `provisional_vad` strategy and
`provisional_vad_pause_secs` key from saved workflow definitions. The existing
`4d92a91182ff_merge_shuwa_branch_with_upstream_pre_.py` states the same reasoning for the previous
occurrence and is the template.

**F-15 — `cb4e61b0b` is superseded and must be dropped.** `git -C pipecat log --oneline 6ad4d4f3..4e6abbc3`
contains `4f7aea2f2 fix(llm): don't defer function calls on unspeakable content (#60)`, which
accumulates `generated_content` and applies `text_generated = has_alnum(generated_content)` — a strict
superset of our per-chunk `.strip()`, catching punctuation-only, markup-only and speakable text split
across chunks. Upstream's `tests/test_openai_llm_function_call_deferral.py` covers all of those and its
test name collides with ours, which is why the test file conflicts. Our test never exercised the
patched line anyway (it computes `bool("\n\n".strip())` itself). This is the
`agent/plans/2026-08-07/Round-0002/00-requirements-anthropic-llm.md` (I5) precedent that `AGENTS.md`
cites: retire, do not rebase.

**F-16 — `c7f0929ba` keeps exactly three deltas, not two.** At `4e6abbc3:src/pipecat/services/minimax/tts.py`
(re-verified for v03): `classify_http_status_code` is imported (line 32), `_base_resp_error` (171) and
`_trailing_base_resp_error` (205) exist and are called at 535 and 587, `language_boost` is in settings
(115) and payload (484–485) — so our error-recovery third and our language-boost dependency are
upstream's now. Still absent: the conditional GroupId (399 is the unconditional
`self._base_url = f"{base_url}?GroupId={group_id}"`), `pronunciation_dict` (no occurrence anywhere in
the file), and the response body on a non-200 (492 is
`error_message = f"MiniMax TTS error: HTTP {response.status}"` with no body, gaining only
`category=classify_http_status_code(response.status)` at 496). The `pronunciation_dict=None` default
entry belongs beside `language_boost=None` at line 332. `import json` is upstream's own (line 13), so
deleting `_describe_empty_response` leaves no dangling import to clean up. **The rebase plan's "keep
exactly two things" and its risk-section check "exactly two things differ" would flag a correct
resolution as a mistake; both reviews corrected it to three. `_describe_empty_response`,
`produced_audio` and the `head` buffer are dropped.**

**F-17 — Both pipecat patches conflict, and the dry run proves the shape.**
`git -C pipecat merge-tree --write-tree --name-only 4e6abbc3 cb4e61b0b` conflicts in
`src/pipecat/services/minimax/tts.py`, `src/pipecat/services/openai/base_llm.py` and
`tests/test_openai_llm_function_call_deferral.py`. Skipping `cb4e61b0b` removes the last two.

**F-18 — Deleting `origin/shuwa-0.0.8` on the pipecat fork would strand already-pushed pins.**
`git -C pipecat ls-remote --heads origin` returns exactly `refs/heads/main` (`2b2b9d528`) and
`refs/heads/shuwa-0.0.8` (`cb4e61b0b`). Every already-pushed `dograh-shuwa` commit, and the workspace
superproject commit that pins `dfa8cd83`, records `cb4e61b0b`, which is reachable only from that
branch. Rename it to `archive/pre-rebase-round-0014`; never delete it. Re-verified live for v03.

**F-19 — The same hazard exists on the dograh-shuwa fork.** `git ls-remote --heads origin` returns
`main` (`90c58319`), `shuwa-current` (`dfa8cd83`) and `shuwa-main` (`dfd71e7b`). Our pre-rebase tip
`dfa8cd83` is currently reachable only from `origin/shuwa-current`; `origin/shuwa-main` stops at Round
0011. The workspace superproject pins `dfa8cd83` (`git -C /rekt-data/pwc-deploy/shuwa ls-tree HEAD dograh-shuwa`
→ `dfa8cd836fd2…`). A force-push of the rebased `shuwa-current` without first pushing an archive branch
makes every existing superproject commit unresolvable on a recursive clone. So when pushes are
authorized, `archive/pre-rebase-round-0014` must go up **before** `shuwa-current` is force-updated.
Re-verified live for v03.

**F-20 — The pipecat rebase must precede the first `pytest`, not follow it.**
`api/tests/test_openai_live_wrapper.py` imports `from pipecat.services.openai.live import events` (31)
and `from pipecat.services.openai.live.llm import OpenAILiveLLMService` (32) at module level, and
`api/tests/test_realtime_conversation_contract.py` imports
`from api.services.pipecat.realtime.openai_live import DograhOpenAILiveLLMService` (29) at module level.
`git -C pipecat ls-tree 6ad4d4f3 src/pipecat/services/openai/` has no `live` entry; `4e6abbc3` does. So
with the gitlink still at `cb4e61b0b` those two files fail at collection.
(`api/services/pipecat/service_factory.py` imports `openai_live` lazily inside a function, so the blast
radius is two test files, not the whole suite — but the ordering conclusion stands.)

**F-21 — The `anthropic` extra is missing from the documented setup, which blocks the verification
gate.** `api/services/pipecat/service_factory.py:6` is `from anthropic import AsyncAnthropic` at module
level. `api/Dockerfile:40` installs `'/tmp/pipecat[anthropic,cartesia,…]'`. But
`upstream/main:scripts/setup_requirements.sh:83` is
`pipecat_install_args=(-e './pipecat[cartesia,deepgram,openai,elevenlabs,groq,google,azure,sarvam,soundfile,silero,webrtc,speechmatics,openrouter,camb,mcp,inworld,smallest,aws-nova-sonic]')`
with no `anthropic`, and `upstream/main:scripts/setup_requirements.ps1:63` is the same list in
`$PipecatInstallArgs`. `4e6abbc3:pyproject.toml:70` does define the extra
(`anthropic = [ "anthropic>=0.49.0,<2" ]`), so adding it is a one-word edit. There is no `venv/` and no
`api/.env.test` in this checkout, so the environment must be built from that script, and until the
extra is added every test that imports `service_factory` errors at collection — which reads as rebase
damage. **The rebase plan's "no change is needed there" is true of the Dockerfile and false of the
repository; both reviews corrected it.**

**F-22 — The ElevenLabs `stability` default is a live, undocumented behaviour change that survives the
rebase.** `upstream/main:api/services/pipecat/service_factory.py:731` is `stability=0.8` hardcoded on
the WebSocket path; ours replaces it with `stability = getattr(user_config.tts, "stability", 1.0)` —
**in the merged tree at line 747, used at 763 and 780** — and
`api/services/configuration/registry.py` declares `stability: float = Field(default=1.0, ge=0.0, le=1.0, …)`
— **in the merged tree at line 1239** (it is at 1165 *before* the rebase; see F-27). So since Round
0007 every ElevenLabs workflow whose operator never opened the field has run at 1.0 where upstream
gives 0.8, for non-v3 models too. Resolved by D-20.

**F-23 — `api/routes/main.py` does not conflict.** The merged file keeps `shuwa_version` /
`shuwa_commit` / `pipecat_commit` on `HealthResponse` (78–80) and
`from api.shuwa_version import SHUWA_VERSION, pipecat_commit, shuwa_commit` (111), returned at 130–132.
The refactor plan predicted a small conflict here; it does not happen, so D2 (nesting the fields) stays
unjustified.

**F-24 — `ConfigurationsDialog.tsx` and `ui/src/client/types.gen.ts` auto-merge.** Upstream's churn on
the dialog since 1.46 is `0 insertions / 31 deletions`, all of it deleting the provisional-VAD field,
nowhere near our block; `types.gen.ts` is +311/−61 and still auto-merges. **So the refactor plan's
rationale for doing P4 before the rebase ("it shrinks a conflicting file") is false, and P4 moves to
after.**

**F-25 — `check-src` is the second net on the pipecat pointer.**
`/rekt-data/pwc-deploy/shuwa/deploy/shuwa/Makefile` computes `SHUWA_SHA` / `PIPECAT_SHA` as build args
from `git -C ../../dograh-shuwa rev-parse HEAD` and `git -C ../../dograh-shuwa/pipecat rev-parse HEAD`
(each with a `-dirty` suffix when `git status --porcelain --untracked-files=no` is non-empty), and
`check-src` refuses to build when `git -C ../../dograh-shuwa submodule status --recursive` prefixes an
entry with `-` or `+`. `/rekt-data/pwc-deploy/shuwa/deploy/shuwa/docker-compose.yaml:62` still reads
`image: minio/minio` while `upstream/main:docker-compose.yaml` is `quay.io/minio/minio`
(upstream `5990e413`, "fix: update MinIO image registry to Quay (#772)").

### Facts added in v02

**F-26 — The rebase was replayed read-only and stops exactly three times.** Simulated with
`git merge-tree --write-tree --merge-base=<commit^> <accumulated> <commit>` + `git commit-tree` against
a scratch `GIT_INDEX_FILE` (no worktree, no ref, no checkout). **Independently re-run for v03 with the
same result.** Conflicts occur at, and only at:

| # | commit | conflict |
|---|---|---|
| 6/16 | `1f2c3f33` "Point the pipecat submodule at our fork" | gitlink `pipecat`, stages base `6ad4d4f3` / ours `4e6abbc3` / theirs `c7f0929ba` |
| 13/16 | `297f651e` "[Round 0010] Keep the line open…" | `ui/src/app/workflow/[workflowId]/settings/page.tsx`, one hunk, one line |
| 14/16 | `dfd71e7b` "[Round 0011] Prompt a quiet caller…" | same file, same one line |

With the three resolutions below applied, the final tree gives `git diff --shortstat upstream/main <result>`
= **89 files changed, 6941 insertions(+), 38 deletions(-)** and `git ls-tree <result> pipecat` =
`cb4e61b0b` (i.e. the pipecat bump *is* reverted — D-1/R-2). Note the stage naming in the rebase: git's
"ours" during a rebase is the *upstream* side, "theirs" is the commit being replayed.

**F-27 — Line numbers move between the pre-rebase file and the post-rebase file. Use the post-rebase
ones.** v01 quoted several pre-rebase numbers. Corrected and re-verified for v03:
`api/services/configuration/registry.py` `stability: float = Field(` is **1165 before / 1239 after**;
`api/services/pipecat/service_factory.py` `stability = getattr(...)` is **649 before / 747 after**
(used at 665/682 before, 763/780 after); `api/routes/workflow_text_chat.py` route decorators are at
**163** (create), **236** (get), **249** (append) and **285** (end).

**F-28 — `CallEndingPolicy()`'s defaults must be the engine's current unset values, not the schema
defaults.** Merged `pipecat_engine.py:248` is `self._end_call_delay_secs: float = 0.0` and `:250` is
`self._user_idle_max_prompts: int = 1` (with explanatory comments at 246–247 and 249), while
`api/schemas/workflow_configurations.py:26,30` are `DEFAULT_END_CALL_DELAY_SECS = 5.0` and
`DEFAULT_USER_IDLE_MAX_PROMPTS = 1`. The schema defaults are applied by `run_pipeline.py:962–967` via
`run_configs.get(key, DEFAULT_*)`, not by the engine. The engine setters clamp:
`self._end_call_delay_secs = max(0.0, float(secs or 0.0))` (1915) and
`self._user_idle_max_prompts = max(1, int(count or 1))` (1919).
`api/services/workflow/text_chat_runner.py:658` and `:960` construct a `PipecatEngine` and **never**
call either setter, so they run on the constructor default. A `CallEndingPolicy()` defaulting
`grace_secs` to 5.0 would therefore change behaviour, and step 13 claims to be behaviour-preserving.
(The change is masked today by `_audio_config is None` on the text-chat path, but that is luck, not
design.) This is the defect v01 shipped; §4 step 13 pins the defaults explicitly.

**F-29 — `api/tests/test_user_idle_prompts.py` is untouched by C1.** It constructs
`UserIdleHandler(engine, max_prompts=n)` directly with a `SimpleNamespace` engine and never goes near
`PipecatEngine` or its setter. C1 keeps `create_user_idle_handler(engine, max_prompts=…)`'s signature
and changes only the engine's call site at merged `pipecat_engine.py:1578–1580`. v01's step-13 check
listed this file among the commit's contents; it must not be there.

**F-30 — The test environment does not exist and cannot be built the documented way, because the live
stack owns the ports.** Re-verified for v03: no `venv/`, no `api/.env`, no `api/.env.test` in this
checkout; `python3` is 3.12.3 and `python3.12 -m venv` works (the script accepts 3.12/3.13 and fails
early otherwise); `uv` is **not** installed (the script curl-installs it, so step 16 needs network);
`scripts/setup_requirements.sh` installs into "the active venv, or PATH python3", so a venv must be
created and activated first, or the install targets the system interpreter; `--dev` also skips
`git submodule update --init --recursive` (lines 57–60), which is what we want after step 15.
`api/.env.test.example` points `DATABASE_URL` at
`postgresql+asyncpg://postgres:postgres@localhost:5432/test_db` and tells you to create the database
inside `docker-compose-local.yaml`'s postgres — but that compose file publishes `5432:5432`,
`6379:6379`, `127.0.0.1:9000:9000` and `127.0.0.1:9001:9001`, and `ss -ltn` shows the **live shuwa
stack already listening on 127.0.0.1:5432, :6379, :9000 and :9001** (55432, 56379 and 59000 are free).
Also: the live deployment's database is named `postgres`, and `api/conftest.py`'s
`get_base_database_url()` connects to `/postgres` for its `CREATE DATABASE` — so pointing
`api/.env.test` at the live server would make the test session open an admin connection to the
production database. §4 step 16 therefore uses two throwaway containers on non-colliding ports.
Note in mitigation: `api/conftest.py:113–154` creates the test database itself
(`CREATE DATABASE "test_db" TEMPLATE template0`) and runs `alembic upgrade head` on it once per
session, so the suite is also the alembic-merge proof; sixteen merged test files use those fixtures, so
the fixture really runs. `api/conftest.py:24–25` also `load_dotenv`s `api/.env.test` itself, so
exporting it in the shell is belt-and-braces, not a requirement.

**F-31 — `X-API-Key` authenticates the text-chat routes, so the regression baseline needs no login
flow.** `api/services/auth/depends.py:33–41`: `get_user(authorization, x_api_key)` checks
`if x_api_key: return await _handle_api_key_auth(x_api_key)` **first** — "API key … takes precedence" —
and `_handle_api_key_auth` (293) "Returns the user who created the API key with the correct
organization context". `get_user_with_selected_organization` (246) then only requires
`user.selected_organization_id`. The `aca-test` stack already holds such a key
(`aicall-admin/deploy/aca/test/.aca-env/config.yaml`, `aca.sync.dograh-api-key`, a `dgr_…` value).
v01's claim that this is "not the ACA `X-API-Key`" is wrong: what is GET-only is ACA's own Go client
(`aicall-admin/code/aca-cli/internal/upstream/client.go`), which constrains ACA, not us. The
email/password route `POST /api/v1/auth/login` (`api/routes/auth.py:86`) with `DOGRAH_USER` /
`DOGRAH_PASSWORD` from `deploy/shuwa/.env` remains the alternative. Request bodies, re-verified against
the merged `api/routes/workflow_text_chat.py:35–53`: `POST …/sessions`
`{name?, initial_context?, annotations?}`; `POST …/messages` `{"text": "…"}` (`text` is required,
`Field(min_length=1)`; `expected_revision` optional); `POST …/end` `{}` (only an optional
`expected_revision`). The router prefix is `/workflow` (line 32) mounted under `/api/v1`
(`api/routes/main.py:44`), and the session id to put in the path comes back as `workflow_run_id` in
`WorkflowRunTextSessionResponse` (line 56). A concrete authenticated GET for the key smoke test is
`GET /api/v1/user/auth/user` (`api/routes/user.py:118`, router prefix `/user` at line 50).

**F-32 — `shuwa-0.0.8` appears in three tracked files, and neither v01's nor v02's version-bump check
could see all of them.** `grep -rn 'shuwa-0\.0\.8'` over the working tree, excluding `.git`,
`node_modules`, `pipecat` and `agent/`, returns exactly: `api/shuwa_version.py:24`, `.gitmodules:4`
(`branch = shuwa-0.0.8`) and `AGENTS.md:158`. v01's step-18 check filtered on
`--include='*.py' --include='*.ts' --include='*.tsx'`, which matches none of `.gitmodules` or
`AGENTS.md`. **v02's replacement is also broken** — see F-37. Precedent for the `AGENTS.md` edit:
Round 0013 (`dfa8cd83`) is an entire round whose non-log content is 1 line of `.gitmodules` and 4 of
`AGENTS.md`.

**F-33 — `make build` is one target that does everything step 20 wants except leave room for the
`pg_dump`.** `/rekt-data/pwc-deploy/shuwa/deploy/shuwa/Makefile`: `build: build-api build-ui` followed
by `docker compose --profile turn up -d api ui`. So `make build` builds both images through
`check-src` with the provenance args **and** recreates the two services, and no separate `make up` is
needed. **But the dump belongs between the two halves** (§6), and `make` gives no hook there, so step
20 runs `make build-api build-ui`, then the dump, then the same
`docker compose --profile turn up -d api ui` the target would have run. Both halves still depend on
`check-src` and still carry `$(COMMITS)`, so nothing is lost by splitting it.
`PIPECAT_SHA` is read from the submodule *working tree* HEAD, which after step 15 is the rebased
commit.

**F-34 — "Visible to the super administrator" means exposed-only, and the six-agent list is right.**
`ListAgents` (`aicall-admin/code/aca-cli/internal/store/api_read.go:552–579`) filters
`where a.organization_id = $1 and a.is_exposed and ($2::boolean or a.id = any($3::bigint[]))` — the
`All` flag (`api_write.go:283`, `All: p.User.Role == "super_admin"`) relaxes only the agent-id
restriction, **never** `is_exposed`. The allow-list is
`aca.sync.agent-ids: [2, 4, 5, 11, 13, 19]` at `deploy/aca/test/.aca-env/config.yaml:27`. Verified
against the live database:

```
 id     | upstream_agent_id | is_exposed | name
 1      | 2                 | t          | 大嶌屋注文受付・ボイスA
 2      | 4                 | t          | ベリーガーデン いちご注文受付・ボイスA
 3      | 12                | f          | 熊本防災案内 - inbound - 熊本KB
 2559   | 11                | t          | フルーツガーデン注文受付
 25566  | 5                 | t          | ベリーガーデン いちご注文受付・ボイスB
 123953 | 14                | f          | Taxi Ordering Demo - inbound - 1
 160346 | 13                | t          | 大嶌屋注文受付・ボイスB
 167355 | 19                | t          | Taxi Ride Demo (test)
```

Eight rows, six exposed. Baselining all eight is a harmless superset; only the six are required, and
only the six block the round.

**F-35 — `AgentRuntime.queue_frame` delegates to the worker.**
`api/services/workflow/agent_runtime.py:135–142`: `async def queue_frame(self, frame)` returns early
with a warning if `self.worker is None`, else `await self.worker.queue_frame(frame)`. And
`stub_agent_runtime(queue_frame=X)` puts `X` on `worker.queue_frame` (line 97), not on the runtime. So
a test that wants to assert on frames must keep its own reference to the mock it passed in, or reach
`engine._active_agent.worker.queue_frame`.

**F-36 — `alembic merge`, `alembic heads` and `alembic history` do not load `env.py` and need no
database.** They read `script_location = %(here)s/alembic` (`api/alembic.ini:6`), which is
`%(here)s`-relative and so cwd-independent; but `prepend_sys_path = .` (line 16) is cwd-relative, and
every in-repo caller (`scripts/makemigrate.sh:33`, `scripts/migrate.sh:24`) runs alembic **from the
repository root**. Do the same. `alembic upgrade head` *does* load `env.py` and does need the database.

### Facts added in v03

**F-37 — v02's version-bump sweep can never pass, because its filter does not match grep's output.**
v02 step 18 check (iii) was
`grep -rn 'shuwa-0\.0\.8' --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=pipecat . | grep -v '^\./agent/'`.
Run on this host, `grep -r … .` prints paths **without** a `./` prefix (`.gitmodules:4:…`,
`agent/logs/…:7:…`), so `grep -v '^\./agent/'` filters nothing and the check returns 50 lines forever,
including after every edit is made. Verified by running it. The working form is
`--exclude-dir=agent`, which grep applies itself:

```bash
grep -rn 'shuwa-0\.0\.8' --exclude-dir=.git --exclude-dir=node_modules \
     --exclude-dir=pipecat --exclude-dir=agent .
```

Before steps 15/18/19 that returns exactly the three lines of F-32; after them, nothing.

**F-38 — The knowledge-base migration cannot be deleted: two later revisions and the live stamp depend
on it.** The chain is `c7a1e4f93b26 → b3d7c1a95e42` (ours, HNSW) `→ 8295ed5886f9` (ours, merging
`b3d7c1a95e42` with upstream's `d4b83a1f6c27`) `→ 4d92a91182ff` (ours, merging `8295ed5886f9` with
upstream's `f3a1c47b9e02`), and the production database is stamped at `4d92a91182ff` (F-14).
`8295ed5886f9_merge_kb_hnsw_index_with_upstream_.py:31` is
`down_revision = ("b3d7c1a95e42", "d4b83a1f6c27")`. Removing `b3d7c1a95e42_kb_chunks_hnsw_index.py`
from `versions/` therefore makes alembic fail to build its revision map — every `alembic upgrade head`,
including the one `scripts/start_services_docker.sh:30` runs under `set -e` at container start, dies
with "Can't locate revision identified by 'b3d7c1a95e42'". This is why D-18 removes code and keeps
migrations.

**F-39 — The knowledge-base patch is the only fork delta in the three code files it touches, so its
removal is a clean restore of upstream.** `git diff --stat upstream/main e23882ce -- api/constants.py api/db/knowledge_base_client.py api/db/models.py`
is `3 files changed, 36 insertions(+), 6 deletions(-)` and every hunk belongs to `82fc5d46`
(`api/constants.py` +6: the `KB_HNSW_EF_SEARCH` block; `api/db/knowledge_base_client.py` +17: the
`from api.constants import KB_HNSW_EF_SEARCH` import and the two `SET LOCAL` statements with their
comment; `api/db/models.py` +19/−6: `ix_kb_chunks_embedding_ivfflat` → `ix_kb_chunks_embedding_hnsw`
and its comment). So after the rebase,
`git checkout upstream/main -- api/constants.py api/db/knowledge_base_client.py api/db/models.py`
produces exactly upstream's content and removes exactly our patch, provably:
`git diff upstream/main -- <those three>` must then be empty.

**F-40 — Only workflow 12 uses a knowledge base, and it is not exposed.** Verified live:
`select distinct w.id, w.name from workflow_definitions d join workflows w on w.id = d.workflow_id where d.workflow_json::text ~ '"document_uuids": \[[^]]' order by w.id;`
returns exactly one row, `12 | 熊本防災案内 - inbound - 熊本KB`. (A naive `like '%document_uuids%'`
matches workflows 1–13, because the key is present-but-empty in every node template — that is the
search that makes it look widely used.) Workflow 12 is `is_exposed = false` in the ACA store (F-34), so
it is invisible to the super administrator and outside the six agents this round must not regress.
The production `knowledge_base_chunks` table holds **336 rows** and carries
`ix_kb_chunks_embedding_hnsw` today.

**F-41 — Plans and reviews are committed with the round, and v02's step 19 forgot them.** `AGENTS.md`
(*Plan Conventions*, *Review Conventions*) calls both "durable project records", and the precedent is
in the tree: `82fc5d46` (Round 0004) committed `agent/plans/2026-08-10/Round-0004/*` and
`agent/reviews/2026-08-10/Round-0004/*` alongside the code. This round's `agent/plans/2026-09-18/`,
`agent/plans/2026-09-19/` and `agent/reviews/2026-09-18/` are currently untracked, so v02's step-19
commit list was incomplete and its "`git status --porcelain` is clean apart from…" check could not
pass.

**F-42 — `api/.env.test` would ship inside the api image.** `.dockerignore` lists `api/.env`, `.git`,
`venv`, `**/node_modules` and others, but **not** `api/.env.test`; `api/Dockerfile:143` is
`COPY --chown=dograh:dograh ./api ./api`. So the file step 16 creates lands in the image built at step
20. Its contents are test placeholders and nothing in the image reads it, but it is debris with a
secret-shaped name, and the fix is one `mv` before the build (step 20). `venv/` is safe — it is in both
`.dockerignore` and `.gitignore:22`, so it neither enters the build context nor makes `check-src`
report the tree dirty.

**F-43 — `redis-cli` is not installed on this host; `pg_isready` is.** v02's step-16 readiness check
used both. Use `docker exec dograh-test-redis redis-cli -a redissecret ping` for the Redis half.

### Facts added in v04

**F-44 — `4e6abbc3` is unreachable from every ref in the `pipecat` submodule. This is the most
load-bearing new fact in v04.** The whole pipecat half of the round rebases *onto* `4e6abbc3`, and
`git -C pipecat rev-parse 4e6abbc3` resolves — which is why v01–v03 treated `git -C pipecat fetch upstream`
as a courtesy ("`4e6abbc3` already resolves locally"). It is not. Verified: the submodule has 148 refs
(4 local branches, 3 `origin/*`, ~32 `upstream/*`, 109 tags) and
`git -C pipecat merge-base --is-ancestor 4e6abbc3 <ref>` succeeds for **none** of them;
`git -C pipecat branch -a --contains 4e6abbc3` and `git -C pipecat tag --contains 4e6abbc3` are both
empty; `refs/remotes/upstream/main` is stale at `6ad4d4f3`. The object is present only because it is
sitting in a pack, unreferenced, along with the 14 commits of `6ad4d4f3..4e6abbc3`. `gc.auto` and
`gc.pruneExpire` are both unset, i.e. the defaults (6700 loose objects, 2 weeks) — so a `git gc` in
that window would strand the entire rebase target.

The remedy is free and the plan already half-had it: `dograh-hq/pipecat`'s `refs/heads/main` **is**
`4e6abbc3` right now (`git -C pipecat ls-remote upstream refs/heads/main` → `4e6abbc3…`), so one
`git -C pipecat fetch upstream` moves `refs/remotes/upstream/main` onto it and the object becomes
reachable. v04 moves that fetch to **step 1**, next to the superproject's fetch, adds a reachability
check to step 1, and adds a belt-and-braces local ref in step 2. Note the corollary: `4e6abbc3` is
**not** on `origin` (`deepera/pipecat`), so step 21's push of `shuwa-main` uploads those 14 upstream
commits too.

**F-45 — both SHAs in the pipecat rebase are derivable, so neither has to be trusted as a literal.**
`git ls-tree upstream/main pipecat` → `4e6abbc3…` (what upstream dograh 1.47 pins, i.e. the pipecat
the 1.47 api code was tested against) and `git ls-tree f729684e pipecat` → `6ad4d4f3…` (what 1.46
pinned, i.e. the base our two patches sit on). This matters because `dograh-hq/pipecat`'s `main` can
advance past `4e6abbc3` at any time: the rebase target is the **pinned** commit, not `upstream/main`,
and step 15 now derives it rather than quoting it.

**F-46 — only commit 15/16 moves the gitlink a second time, not 15/16 and 16/16.** Walking all sixteen
commits with `git ls-tree <c> pipecat` against `git ls-tree <c>^ pipecat`: `1f2c3f33` (6/16) moves it
`6ad4d4f3 → c7f0929ba`, `28f49a1b` (15/16) moves it `c7f0929ba → cb4e61b0b`, and no other commit
touches it — `dfa8cd83` (16/16) changes `.gitmodules` and `AGENTS.md` only. D-1's parenthetical is
corrected accordingly. The substance is unchanged: taking the replayed side at 6/16 is still the only
resolution that lets 15/16 apply without a second conflict.

**F-47 — the step-5 index surgery and the mid-rebase submodule drift are both safe, and this was
tested rather than assumed.** (i) `git update-index --cacheinfo 160000,<sha>,pipecat` against an index
carrying stages 1/2/3 for `pipecat` collapses them to a single stage-0 entry — reproduced in a scratch
repository built with `git update-index --index-info`: three unmerged entries in, one stage-0 entry
out, `git ls-files -u` empty, `git write-tree` succeeds. (ii) Between 6/16 and 15/16 the index says
`c7f0929ba` while the submodule worktree stays at `cb4e61b0b`; git's `verify_uptodate` applies the
historic "a submodule may be out of sync with the superproject index" policy for gitlinks unless
`submodule.recurse` is on, and `git config --get submodule.recurse` is unset here. So the rebase does
not refuse, and `git status` merely reports `modified: pipecat (new commits)` for nine commits — which
is exactly why step 4's "do not run `git submodule update`" warning matters.

**F-48 — the text-chat response exposes everything the regression needs to be judged mechanically.**
`WorkflowRunTextSessionResponse` (merged `api/routes/workflow_text_chat.py:55–70`) carries `state`,
`is_completed`, `gathered_context`, `session_data` and `checkpoint`. `checkpoint` is
`{version, anchor_turn_id, current_node_id, messages, gathered_context, tool_state}`
(`api/services/workflow/text_chat_runner.py:126–135`). `session_data.turns[*]` is
`{id, status, created_at, user_message, assistant_message, events, usage}`
(`api/services/workflow/text_chat_session_service.py:508–525`), and `events` is filled from
`TextChatTurnExecutionResult.events` (`…:405`). The event vocabulary is fixed and small:
`tool_call_started` `{function_name, tool_call_id, arguments}` and `tool_call_result`
`{function_name, tool_call_id, result}` (`text_chat_runner.py:337,347`), `session_end` and
`session_cancelled` `{reason}` (`:356,359`), `execution_error` `{message}`
(`text_chat_session_service.py:540`), and `node_transition`
`{node_id, node_name, previous_node_id, previous_node_name, allow_interrupt}` (`text_chat_runner.py:621`).
§5 now names these and gives a pass rule; v01–v03 said only "compare the structure".

**F-49 — the live `/health` does not match what §5 told the executing agent to expect.** Queried on
2026-09-19: `version: 1.46.0`, `shuwa_version: shuwa-0.0.8`, `shuwa_commit: 28f49a1b…`,
`pipecat_commit: cb4e61b0b…`, `signup_enabled: false`, **`turn_enabled: false`**,
`backend_api_endpoint: https://dograh.chiachair.com`. v03's smoke expected `turn_enabled: true`
(`turn_enabled` is `ENABLE_COTURN`, merged `api/routes/main.py:137`), so a correct build would have
read as a regression. Also worth knowing: the **running image is Round 0012 (`28f49a1b`), one commit
behind `shuwa-current`** — harmless, because Round 0013's entire non-log content is one line of
`.gitmodules` and four of `AGENTS.md`, but it means the step-3b baseline is taken against `28f49a1b`,
not `dfa8cd83`. §5 now compares the after-`/health` against a baseline captured at step 3b instead of
against literals.

### Facts added in v05

**F-50 — Three recursive `grep` checks report a false failure on a correct tree, because of the
`__pycache__` that this plan's own step 7 creates.** Step 7's check runs `python3 -m compileall -q api/`.
A CPython `.pyc` stores every attribute name (`co_names`) and every string constant of the module it
was compiled from, so `api/services/workflow/__pycache__/pipecat_engine.cpython-312.pyc` contains the
literal text `_end_call_delay_secs`, `api/__pycache__/shuwa_version.cpython-312.pyc` contains
`shuwa-0.0.8`, and `api/__pycache__/constants.cpython-312.pyc` contains `KB_HNSW_EF_SEARCH`. Editing
the `.py` does not rewrite the `.pyc`; only re-importing the module does. Reproduced on this host with
GNU grep 3.11: a two-line module compiled with `compileall`, then
`grep -rn 'shuwa-0\.0\.8' .` → `grep: ./__pycache__/m.cpython-312.pyc: binary file matches`,
exit 0. So step 13's `grep -rn '_end_call_delay_secs\|_user_idle_max_prompts' api/` (run after step 7
and before anything re-imports the engine), step 13b's check (ii), and step 18's check (iii) would all
report a match after a perfectly correct edit. Every recursive `grep` in §4 now carries
`--exclude-dir=__pycache__`. (A `grep` wrapper that passes `-I` and honours `.gitignore` — some agent
shells install one — masks this; the commands must be correct without it.)

**F-51 — the UI build *is* the type-check, so the dependency-array resolutions are gated by
`build-ui`, not by a step anyone runs by hand.** `ui/next.config.ts` sets neither
`typescript.ignoreBuildErrors` nor `eslint.ignoreDuringBuilds` (verified: `grep` for both returns
nothing), and `ui/Dockerfile:48` is `RUN npm run build`, so `next build` type-checks inside the image
and a surviving `provisionalVadPauseSecs` fails `make build-ui` with TS2304. That is a real gate, but
it is the *last* one in the round: it fires after the production `pg_dump` and after the ~1.7 GB api
build. §5 called `npx tsc --noEmit` "the required check" while no numbered step ran it, and on this
host `npm ci` runs off-`.nvmrc` (Node 25 against a pinned v24.11.1, §0). Cheap insurance instead:
step 7 now greps the two identifiers the resolutions depend on, which are declared in the merged file
at lines 276–277 (`const [endCallDelaySecs, setEndCallDelaySecs] = useState(...)` and
`const [userIdleMaxPrompts, setUserIdleMaxPrompts] = useState(...)`) and used at 337–338, 353, 425–426,
826 and 844 — so a resolution that names an identifier the file does not declare is caught eight steps
before the build, mechanically, with no Node at all.

**F-52 — nothing else in the round's three-repository ordering bites, and each possibility was tested
rather than assumed.** (i) None of the sixteen replayed commits is a merge commit
(`git rev-list --merges upstream/main..shuwa-current` = 0) and none of them replays to a tree equal to
its parent's — checked one by one in the replay — so `git rebase`'s default `--empty=drop` cannot
silently reduce the count and step 7's "16" is safe. (ii) `pipecat` has **no** nested submodule at
either `cb4e61b0b` or `4e6abbc3` (no `.gitmodules`, no gitlink in the tree), so `check-src`'s
`git submodule status --recursive` cannot start failing because of the bump. (iii) Upstream 1.47 adds
**no** hard-required environment variable: the only additions to `api/constants.py` are
`ENABLE_PROMETHEUS_METRICS` (an `os.getenv` with a `"false"` default) and a plain integer constant, no
new `os.environ[...]` appears anywhere under `api/` in the 1.46→1.47 diff, and
`scripts/start_services_docker.sh` is byte-identical across the window — so the api container has no
new start-up requirement to satisfy after step 20. (iv) `dograh-shuwa/.git` is a real **directory**
(only `asterisk` lives under the workspace superproject's `.git/modules`), so §6's
`test ! -e .git/rebase-merge` is a meaningful test there; `pipecat/.git` is a **file**, which is why
§6 now uses `git -C pipecat rev-parse --git-path rebase-merge` for the submodule half rather than a
literal path. (v) `/home/rekt/deploy/shuwa` resolves to `/rekt-data/pwc-deploy/shuwa`, and the running
`shuwa-api-1` carries `com.docker.compose.project.working_dir=/rekt-data/pwc-deploy/shuwa/deploy/shuwa`
— step 20's directory is the one that owns the live stack, not a second copy.

## 3. Decisions

### Decisions taken (with the reasoning, and who was wrong)

**D-1 — Resolve the gitlink conflict "ours" at commit 6/16 and fix the pointer at the end.** The three
stages are base `6ad4d4f3`, upstream side `4e6abbc3`, replayed side `c7f0929ba` (F-26). Git will not
auto-resolve a gitlink. Taking the replayed side is the only resolution that lets commit 15/16
(`28f49a1b`) — the one other commit that moves the gitlink, `c7f0929ba → cb4e61b0b`; 16/16 does not
touch it, F-46 — replay without further conflict. The consequence must be held onto: **the finished
rebase reverts upstream's pipecat bump and nothing warns** (F-26 confirms the final gitlink is
`cb4e61b0b`). Step 15's ancestry check is the guard.

**D-2 — Resolve the settings-page dependency array by taking upstream's list and inserting our
identifiers, dropping `provisionalVadPauseSecs`.** Forced, not a judgement call: reintroducing the
retired identifier is a TypeScript TS2304, while `endCallDelaySecs` and `userIdleMaxPrompts` are
genuinely declared, compared, submitted and rendered in the file.

**D-3 — The grace-period hunk is a blocking production repair (C0), done during the rebase.** Queue on
`self.call_worker`, keep the hunk where the merge put it — immediately before the
`logger.debug(... queueing frame ...)` / `await self.call_worker.queue_frame(frame_to_push)` pair. That
placement is *verified* safe rather than assumed: `cancel_all()` has emptied `_output_scopes` so
`after_output`'s `note_output()` mismarks nothing (F-6), `_mute_pipeline` gates caller input only
(F-6), and `retire_agents` returns without awaiting anything on a single-agent call (F-5).

**D-4 — C3 is folded into the rebase.** `if self.is_call_disposed():` instead of
`if self._call_disposed:` in `_create_transition_func`. One line, inside a region already being edited,
using the accessor upstream defines at merged line 1957 and already calls at 1440 and 1463 (both inside
`queue_speech`, which begins at 1405). Both reviews agree.

**D-5 — C1 (`CallEndingPolicy`) is folded into this round, as its own commit placed after a green
checkpoint.** The two reviews disagree: the second review argues for folding C1 in; the **first review
argues the opposite** — "In particular C1 (the `CallEndingPolicy` object) must **not** be folded in…
Fold in the *rewrite*, schedule the *abstraction*." This plan sides with the second review, for its
reason: the grace-period hunk, `create_user_idle_handler`'s argument and `test_end_call_delay.py` and
`test_end_node_transition.py` must be rewritten during this round anyway (F-4, F-8, F-9, F-11), so
deferring C1 means touching `_end_call`, `run_pipeline` and the same test files twice, in two rounds,
for the same features. The first review's caution is honoured by **sequencing**: step 12 lands C0 + C3
+ the minimal fixture repair and gets the suite green; step 13 lands C1 as a separate,
behaviour-preserving commit on top. If the real-call smoke misbehaves, `git revert` of one commit
restores a green, working checkpoint with the plain repaired hunk, and the debugging has one variable
(upstream's new teardown) instead of two. The cost is that `test_end_call_delay.py` is edited one and a
half times; the second edit is mechanical.

**D-6 — Add a merge revision with `down_revision = ("4d92a91182ff", "3a7b91c5d402")`; never
re-parent.** F-13 and F-14.

**D-7 — Pipecat: skip `cb4e61b0b`; rebase `c7f0929ba` down to three deltas.** Conditional `?GroupId=`,
`pronunciation_dict` (settings field + docstring lines + default entry + `{"tone": [...]}` payload
key), and the response body in the non-200 `ErrorFrame` message. Drop `_describe_empty_response`,
`produced_audio` and the `head` buffer, and reword the commit message so its third paragraph no longer
describes behaviour upstream now owns. F-15, F-16.

**D-8 — Rename the old pipecat branch to `archive/pre-rebase-round-0014` instead of deleting it.**
Forced by F-18. Extended by D-19, which decides what the *new* branch is called.

**D-9 — S1 (`anthropic` in `scripts/setup_requirements.sh` and `.ps1`) is applied after the rebase and
before the first `pytest`,** on top of upstream's new `pipecat_install_args=(…)` / `$PipecatInstallArgs`
array form. Doing it before the rebase guarantees a conflict in a file we otherwise take wholesale;
doing it after the test run means the test run cannot happen. F-21.

**D-10 — The pipecat rebase and the gitlink re-record happen *before* the environment build and the
first `pytest`.** This reorders both source plans. F-20 is the reason: two upstream test files import
`pipecat.services.openai.live`, which does not exist below `4e6abbc3`, so a suite run against the
still-reverted pointer reports collection errors that look like rebase damage and are not. It also
means the venv is built once, against the pipecat tree we are actually shipping.

**D-11 — P4 moves to after the rebase (FR-2); S2 is skipped entirely; D4 moves to after (FR-6); P1 and
P2 fold in; the "before the rebase" bucket holds only the archive branches, the clean-tree/upstream
checks, the decisions and the regression baseline.** P4's stated benefit is false (F-24). S2 is not
merely re-timed but dropped: both files it would touch auto-merged, so the benefit was hypothetical,
and running a formatter over the branch before a rebase rewrites the very sixteen commits about to be
replayed; it also needs ruff in a venv that does not exist yet. The three misordered import blocks are
recorded in the round summary as a known, harmless drift. D4 cannot be written or run today and would
have to be re-read against a file upstream rewrote by +201/−43.

**D-12 — Do not regenerate `openapi.json` / `types.gen.ts` this round (FR-1).** Both reviews landed in
the same place by different routes; our eight hand-edited lines auto-merge, so the drift costs the
rebase nothing now.

**D-13 — Fixtures are rebuilt on `engine._active_agent` and `stub_agent_runtime`, and the happy-path
transition test is removed this round with its replacement scheduled.** F-9 makes the rebase plan's
`engine.active_agent = …` recipe uncompilable. F-10 supplies the tool. F-11 means the disposed case —
the one our guard exists for — stays a cheap stub, while the happy-path case would have to
re-implement seven pieces of engine machinery. It is deleted, the coverage gap is written down in the
round summary, and FR-6 restores it on `run_engine_test_pipeline`.

**D-14 — No pushes this round.** §1, and step 21.

### Decisions added in v02

**D-15 — `CallEndingPolicy`'s dataclass defaults are the engine's current unset values (`grace_secs=0.0`,
`max_idle_prompts=1`), and `from_run_configs` carries the schema defaults.** Forced by F-28: any other
choice makes step 13 a behaviour change while claiming to be behaviour-preserving. The exact code is in
step 13.

**D-16 — The test environment is two throwaway containers on non-colliding ports, not
`docker-compose-local.yaml` and not the live database.** Forced by F-30. Full recipe in step 16.

**D-17 — The voice-agent regression authenticates with the ACA stack's Dograh `X-API-Key`.** F-31; it
removes the login flow from the critical path of step 3b, which is the one step that cannot be redone.
Fall back to `POST /api/v1/auth/login` only if the key is rejected.

### Decisions added in v03 — the three user answers

**D-18 (was U-3) — Remove the Round 0004 knowledge-base HNSW patch this round: delete the code, the
model change and the test; keep the three migration files.** The user's instruction was "the knowledge
base patch can be removed if it has no effect on the voice agents for test", and it has none: the super
administrator's scope is the six exposed agents on Dograh workflows 2, 4, 5, 11, 13 and 19 (F-34), and
the only workflow with a non-empty `document_uuids` is workflow 12, which is not exposed (F-40). So the
patch is removed rather than offered upstream, and FR-10 is retired.

*The shape of the removal, and why.* Two routes were considered.

- **(a) Keep the migration files; remove only the code, the model index definition and the test.**
  Chosen.
- **(b) Add a downgrade path — delete `b3d7c1a95e42_kb_chunks_hnsw_index.py`, or add a new migration
  that drops the HNSW index and restores the IVFFlat one.** Rejected.

Deleting the revision file is not merely untidy, it is a boot failure: `8295ed5886f9`'s
`down_revision` is `("b3d7c1a95e42", "d4b83a1f6c27")` and `4d92a91182ff` descends from that, and the
production database is stamped at `4d92a91182ff` (F-38). Alembic builds its whole revision map before
doing anything, so a missing `b3d7c1a95e42` breaks `alembic upgrade head` — the command
`scripts/start_services_docker.sh:30` runs under `set -e` at api start-up. Re-pointing
`8295ed5886f9.down_revision` at `("c7a1e4f93b26", "d4b83a1f6c27")` would keep the map consistent, but
it rewrites the recorded history of a migration that has actually run on the production database and
on every other environment, for no operational gain. Adding a *new* migration to restore IVFFlat was
rejected on three grounds: it creates another fork-owned revision — exactly the recurring alembic-merge
cost this removal is meant to reduce; it would deliberately reinstate an index measured at 50.7%
recall; and it is unnecessary, because upstream's code runs correctly against an HNSW index on the same
operator class.

*Alembic consequences — none.* The removal touches no file under `api/alembic/versions/`. The head
count is unchanged (two before step 14, one after), the new merge revision's parents are still
`("4d92a91182ff", "3a7b91c5d402")` (D-6), and the production stamp stays valid. `b3d7c1a95e42`,
`8295ed5886f9` and `4d92a91182ff` all remain in the tree and remain ours — the two merge revisions
exist *because* of `b3d7c1a95e42` and go on existing.

*Residual state, which the round summary must record.* The production database keeps
`ix_kb_chunks_embedding_hnsw` on `knowledge_base_chunks` (336 rows today, F-40) while
`api/db/models.py` goes back to declaring `ix_kb_chunks_embedding_ivfflat`. Consequences, all benign
and all written down rather than fixed: (i) a future `alembic revision --autogenerate` will propose
recreating the IVFFlat index — review it, do not accept it blindly; (ii) upstream's query path has no
`hnsw.iterative_scan`, and a *filtered* HNSW scan without it can return zero rows once the table is
large enough for the planner to choose the index — at 336 rows the planner sequentially scans and the
question does not arise, and if a large knowledge base is ever loaded the one-line recovery is
`DROP INDEX ix_kb_chunks_embedding_hnsw;`, which restores a sequential scan (full recall, slower)
rather than the defective IVFFlat index; (iii) `api/tests/test_knowledge_base_vector_index.py` is
deleted, so nothing tests the migration any more — the migration itself still runs in every
`alembic upgrade head`, including the one inside the pytest session fixture.

*What is not touched.* The Round 0004 records under `agent/` — `agent/logs/2026-08-10/Round-0004/`,
`agent/plans/2026-08-10/Round-0004/`, `agent/reviews/2026-08-10/Round-0004/` — stay exactly as they
are. They record what happened, and what happened is not undone by this round; the Round 0014 summary
records the removal and points back at them.

*Where in the procedure.* **Step 13b**, its own commit, after the C1 commit and before the alembic
step, so the first full `pytest` at step 17 already sees the final tree. Its proving check is exact
upstream parity (F-39).

**D-19 (was U-1) — Retire the per-version pipecat branch rename. The stable branch is `shuwa-main`.**
The user's decision: one stable name for our pipecat patches, the old `shuwa-0.0.8` kept as
`archive/pre-rebase-round-0014`, and `AGENTS.md` plus `.gitmodules` amended in this round.

*The name.* `shuwa-main`. Chosen over a bare `shuwa` because it matches what the dograh fork already
calls its integration branch (`deepera/dograh` has `shuwa-main`, and `AGENTS.md` *Git Workflow* names
it), so one convention covers both repositories and "main" says what the branch is for: our line of
development on top of upstream's `main`. In the pipecat fork `main` already tracks upstream, so
`shuwa-main` reads as its counterpart. Say so once in `AGENTS.md` and never rename it again. (If the
user prefers the bare `shuwa`, it is a find-and-replace across step 15, step 19's `AGENTS.md` text and
`.gitmodules`, and nothing else changes.)

*What changes.* Step 15 creates `shuwa-main` (not `shuwa-0.0.9`) from `shuwa-0.0.8` and rebases it;
`.gitmodules:4` becomes `branch = shuwa-main`; `AGENTS.md`'s *The `pipecat` submodule* section loses
the rename convention and gains the stable-name statement plus the archive rule; the local
`shuwa-0.0.8` is deleted only after `archive/pre-rebase-round-0014` exists at the same commit, so §6's
rollback names the archive ref. FR-9 is retired.

*Why the convention goes.* `AGENTS.md` already concedes the argument in its own words — "The recorded
commit is authoritative; the `branch` key in `.gitmodules` is provenance only" — and the at-a-glance
version mapping the rename bought is served better by `PIPECAT_COMMIT` on the Platform Settings page.
The cost it imposed is on the record: Round 0013 (`dfa8cd83`) is an entire round whose non-log content
is one line of `.gitmodules` and four of `AGENTS.md`.

**D-20 (was U-2) — Keep the ElevenLabs `stability` default at 1.0, and document the divergence in
`AGENTS.md` as well as in the round log.** The user's decision. Returning to upstream's 0.8 would
change the voice of every agent tuned by ear since Round 0007; a silent change back is worse than the
silent change out (F-22). So `api/services/configuration/registry.py` keeps `default=1.0` and gains a
sentence in the field description saying the default differs from upstream's hardcoded 0.8 for non-v3
models, and `AGENTS.md` gains a new short section, **Deliberate divergences from upstream defaults**,
whose first (and currently only) row is this one. The point of putting it in `AGENTS.md` rather than
only in a round log is that the next rebase must re-decide it deliberately instead of silently
inheriting whatever upstream does next. Edited at step 18 (`registry.py`) and step 19 (`AGENTS.md`).

### Decisions for the user

**None open.** U-1, U-2 and U-3 are answered and appear above as D-19, D-20 and D-18.

## 4. The procedure

Twenty-three steps (21 numbered, plus 3b and 13b). Run them in order. Every step ends with the check
that proves it worked; do not proceed past a failing check. All paths are relative to
`/rekt-data/pwc-deploy/shuwa/dograh-shuwa` unless stated. Read §0 first: three commands in this
procedure need a host that this checkout has never talked to, and four tools the plan used to assume
are not installed.

**Which steps commit.** Steps 12, 13 and 13b are their own commits. Steps 14, 15, 16 and 18 leave their
work staged or in the tree and are swept into **one** commit at step 19; nothing between 14 and 18
commits on its own. So the round ends with the 16 replayed commits plus exactly **four** new ones —
and then a **fifth**, small one at step 20, holding the acceptance evidence that can only exist after
the deployment is rebuilt (see step 20, *Housekeeping after the smoke*). Nothing else commits, and
nothing is amended: `AGENTS.md` (*Git Workflow*) says "Do not amend commits unless explicitly asked".

### Phase A — before the rebase

**Step 1 — Confirm the starting state, and make the rebase target reachable.** `git rev-parse HEAD` is
`dfa8cd83…`; `git rev-parse --abbrev-ref HEAD` is `shuwa-current`; `git status --porcelain` shows only
untracked `agent/` paths; `git fetch upstream && git log -1 --oneline upstream/main` is `17abfb5e`;
`git ls-tree HEAD pipecat` is `cb4e61b0b…`; `git -C pipecat rev-parse HEAD` matches it and
`git -C pipecat branch --show-current` is `shuwa-0.0.8`; `git -C pipecat remote -v` shows `upstream`
fetch = `https://github.com/dograh-hq/pipecat.git` and push = `DISABLE` (re-add per `AGENTS.md` if
missing — remotes live in `.git/modules/pipecat/config` and are not cloned). `git config --get submodule.recurse`
is empty (F-47 depends on it).

**Then fetch in the submodule too, here and not at step 15 (F-44):**

```bash
git -C pipecat fetch upstream
git -C pipecat merge-base --is-ancestor 4e6abbc3 upstream/main && echo "4e6abbc3 is reachable"
```

This is not housekeeping. `4e6abbc3` — the commit the entire pipecat half of the round rebases onto —
resolves locally but is reachable from **none** of the submodule's 148 refs; it survives as an
unreferenced packed object, and a `git gc` would take it and the fourteen commits behind it. The fetch
moves `refs/remotes/upstream/main` from the stale `6ad4d4f3` onto `4e6abbc3`, which is where
`dograh-hq/pipecat`'s `main` sits today, and the object becomes reachable. Doing it at step 1 also
means a network failure is discovered before anything is rewritten rather than eight steps in.

**Check:** all nine states above match, and the `merge-base --is-ancestor` line prints. If
`git status` shows tracked modifications, stop and resolve them first. Untracked files under `agent/`
are expected and harmless: none of the sixteen replayed commits creates any of them (verified —
`git diff --name-only upstream/main...shuwa-current -- agent/` contains no
`agent/logs/2026-09-14/Round-0014/*`, `agent/plans/2026-09-1{8,9}/*` or `agent/reviews/2026-09-18/*`
path), so the rebase will not refuse to overwrite them.

**Step 2 — Create the archive branches, and a safety ref for the rebase target.**
`git branch archive/pre-rebase-round-0014 shuwa-current` (matching the existing
`archive/pre-rebase-round-{0001,0006,0009}`), and in the submodule
`git -C pipecat branch archive/pre-rebase-round-0014 shuwa-0.0.8` (matching
`archive/pre-rebase-round-{0006,0009}` there). Neither name exists yet in either repository.

Then pin the rebase target locally, so it stays reachable even if `dograh-hq/pipecat` moves `main`
before step 15 runs (F-44, F-45):

```bash
git -C pipecat tag pipecat-1.10-target $(git ls-tree upstream/main pipecat | awk '{print $3}')
```

— run from this repository's root, so `upstream/main` is the **dograh** ref and the `awk` yields
`4e6abbc3…`, the pipecat commit upstream 1.47 pins. (`git tag` in the submodule, `ls-tree` in the
superproject: the command line above does both, which is deliberate — do not "simplify" it by dropping
one of the `-C`s.)

**Check:** `git rev-parse archive/pre-rebase-round-0014` = `dfa8cd83…`,
`git -C pipecat rev-parse archive/pre-rebase-round-0014` = `cb4e61b0b…`, and
`git -C pipecat rev-parse pipecat-1.10-target` = `4e6abbc3…`. The first two refs are the whole
rollback story (§6); the third is insurance, and step 21 does not push it.

**Step 3 — Record the decisions in the round log before touching code.** D-18 (remove the
knowledge-base patch), D-19 (`shuwa-main`, stable) and D-20 (`stability` stays 1.0, documented) are the
user's answers to what were U-3, U-1 and U-2. Write them, with the user's wording, into
`agent/logs/2026-09-14/Round-0014/session.md`. **Check:** the three answers are in the round log before
step 4 starts.

**Step 3b — Capture the voice-agent baseline, while shuwa-0.0.8 is still the running image.** This is
the only step in the round that cannot be redone later: once step 20 replaces the api image,
reproducing the "before" behaviour costs a full rollback (§6). Procedure:

1. Enumerate the exposed agents (do not trust the list in §5 — it is configuration and can change):
   ```bash
   docker exec aca-test-db-1 psql -U aca -d aca -c \
    "select a.id, a.upstream_agent_id as dograh_workflow_id, a.name
       from agents a where a.organization_id = 1000 and a.is_exposed order by a.id;"
   ```
2. Take the Dograh API key from
   `/rekt-data/pwc-deploy/shuwa/aicall-admin/deploy/aca/test/.aca-env/config.yaml`
   (`aca.sync.dograh-api-key`, a `dgr_…` value) and send it as the `X-API-Key` header (F-31). Confirm
   it works before spending a conversation on it:
   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' -H "X-API-Key: $KEY" \
     https://dograh.chiachair.com/api/v1/user/auth/user     # expect 200
   ```
   A 401/400 means fall back to `POST /api/v1/auth/login` with `DOGRAH_USER`/`DOGRAH_PASSWORD` from
   `/rekt-data/pwc-deploy/shuwa/deploy/shuwa/.env` and use the returned JWT as
   `Authorization: Bearer …`. Never echo the key or the password.
3. Save the pre-rebase `/health` verbatim as part of the baseline — §5 compares against it rather than
   against literals, because the live deployment's `turn_enabled` is `false`, not the `true` v03
   expected (F-49), and because the running image is Round 0012 (`28f49a1b`), one commit behind
   `shuwa-current`:
   ```bash
   curl -s http://localhost:8000/api/v1/health \
     > agent/logs/2026-09-14/Round-0014/baseline/health-before.json
   ```
4. Run the scripted text-chat conversations of §5 against the live deployment, saving every response
   body verbatim under `agent/logs/2026-09-14/Round-0014/baseline/<workflow_id>/`, and save the
   **last** body of each conversation (the `…/end` response) as
   `…/baseline/<workflow_id>/final.json`. That one file is what the extractor below reads — the
   session accumulates, so the last body carries every turn — and §5's comparison loop names it, so
   the "after" run must use the same layout under `…/Round-0014/after/<workflow_id>/final.json`.
5. **Write the comparison extractor now, not after the rebase**, as
   `agent/logs/2026-09-14/Round-0014/summarize_text_chat.py`, and run it over the baseline bodies. The
   same file, unedited, produces the "after" summaries at step 20; two summaries made by two different
   ad-hoc commands are not comparable, and that is how a regression gets talked away. `jq` is **not
   installed on this host** (§0), so this is `python3`. What it must extract is fixed by F-48:

   ```python
   # reads one saved response body (the last one of a conversation is enough: the
   # session accumulates) and prints the comparable shape
   import json, sys
   d = json.load(open(sys.argv[1]))
   turns = (d.get("session_data") or {}).get("turns") or []
   events = [e for t in turns for e in (t.get("events") or [])]
   out = {
       "state": d.get("state"),
       "is_completed": d.get("is_completed"),
       "current_node_id": (d.get("checkpoint") or {}).get("current_node_id"),
       "nodes": [e["payload"]["node_id"] for e in events if e["type"] == "node_transition"],
       "tools": [e["payload"]["function_name"] for e in events if e["type"] == "tool_call_started"],
       "vars": sorted(((d.get("checkpoint") or {}).get("gathered_context") or {}).keys()),
       "run_vars": sorted((d.get("gathered_context") or {}).keys()),
       "faults": [e["type"] for e in events
                  if e["type"] in ("execution_error", "session_cancelled")],
       "ends": [e["payload"].get("reason") for e in events if e["type"] == "session_end"],
   }
   print(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True))
   ```

**Check:** one saved transcript per exposed workflow, each reaching its end node; one
`health-before.json`; and one summary per workflow produced by `summarize_text_chat.py`, each with a
non-empty `nodes` list and `is_completed: true`. A baseline whose own `is_completed` is `false`, or
whose `faults` is non-empty, is not a baseline — fix the script and re-run it **before** step 4,
because after step 20 there is no cheap way back (§6).

### Phase B — the rebase

**Step 4 — Rebase.** `git rebase upstream/main`. It replays sixteen commits and stops exactly three
times (F-26). **Do not run `git submodule update` at any point during the rebase**: the submodule
working tree stays at `cb4e61b0b` throughout and that is correct, because the last replayed commit
records `cb4e61b0b` again. **Check:** it stops first at commit 6/16, `1f2c3f33` "Point the pipecat
submodule at our fork", with `CONFLICT (submodule): Merge conflict in pipecat`.

**Step 5 — Conflict 1, the gitlink (commit 6/16).** `.gitmodules` and `AGENTS.md` in the same commit
merge cleanly; only the gitlink is in conflict. Take the replayed side and continue:

```bash
git update-index --cacheinfo 160000,c7f0929ba01ee9fb8afd75c2988480faf7cc1499,pipecat
GIT_EDITOR=true git rebase --continue
```

(`update-index --cacheinfo` resolves the index entry to stage 0 without touching the submodule
checkout, which is why the "do not run `git submodule update`" note above is safe.)
**Check:** the rebase moves on and stops next at commit 13/16, `297f651e` "[Round 0010] Keep the line
open for a moment before hanging up", with a conflict in
`ui/src/app/workflow/[workflowId]/settings/page.tsx`.

**Step 6 — Conflicts 2 and 3, the `useCallback` dependency array (commits 13/16 and 14/16).** Both are
a single one-line hunk, in `GeneralSection`, on the line feeding `useUnsavedChanges("general", isDirty)`.
Both conflict blocks were read out of the replay oracle (F-26); the exact replacement lines are:

*After 13/16* — upstream's list with `endCallDelaySecs` inserted after `maxUserIdleTimeout` and
`provisionalVadPauseSecs` dropped (four-space indent):

```
    }, [name, workflowName, ambientNoiseConfig, maxCallDuration, maxUserIdleTimeout, endCallDelaySecs, smartTurnStopSecs, turnStartStrategy, turnStartMinWords, turnStopStrategy, contextCompactionEnabled, normalizedCallDispositions, includeTranscriptEndTimestamps, externalPbxFieldMappings, externalPbxLeadHeaders, workflowConfigurations]);
```

*After 14/16* — the same with `userIdleMaxPrompts` inserted after `endCallDelaySecs`:

```
    }, [name, workflowName, ambientNoiseConfig, maxCallDuration, maxUserIdleTimeout, endCallDelaySecs, userIdleMaxPrompts, smartTurnStopSecs, turnStartStrategy, turnStartMinWords, turnStopStrategy, contextCompactionEnabled, normalizedCallDispositions, includeTranscriptEndTimestamps, externalPbxFieldMappings, externalPbxLeadHeaders, workflowConfigurations]);
```

After each: `git add 'ui/src/app/workflow/[workflowId]/settings/page.tsx' && GIT_EDITOR=true git rebase --continue`.
**Check after the second:** `grep -c provisionalVadPauseSecs 'ui/src/app/workflow/[workflowId]/settings/page.tsx'`
is 0, and the rebase reports success after commits 15/16 (`28f49a1b`) and 16/16 (`dfa8cd83`) apply
cleanly.

**Step 7 — Confirm the replay carried everything.** `git rebase --show-current-patch` errors (no rebase
in progress); `git log --oneline upstream/main..HEAD | wc -l` is 16 (safe as an exact number: none of
the sixteen is a merge commit and none replays to an unchanged tree, so `--empty=drop` has nothing to
drop — F-52);
`git diff --shortstat upstream/main..HEAD` is **89 files changed, 6941 insertions(+), 38 deletions(-)**
(F-26 — an exact match, not "roughly"); `python3 -m compileall -q api/` is clean (it writes
`__pycache__`, which `.gitignore:1` covers — and which is why every recursive `grep` from here on
carries `--exclude-dir=__pycache__`, F-50).

**Then prove the two conflict resolutions name only identifiers the file declares** — this is the
cheap stand-in for a type-check, and the reason it is here rather than at step 20 is F-51: the real
gate is `next build` inside `make build-ui`, which fires after the production `pg_dump` and after the
api image:

```bash
F='ui/src/app/workflow/[workflowId]/settings/page.tsx'
grep -c provisionalVadPauseSecs "$F"                      # 0
grep -n 'const \[endCallDelaySecs\|const \[userIdleMaxPrompts' "$F"   # two lines (merged 276, 277)
grep -c '<<<<<<<\|>>>>>>>' "$F"                            # 0
```

**Check:** all four of the first group, and all three greps above. Read the *printed number*, not the
exit status: `grep -c` exits 1 when the count is 0, so a correct result looks like a failed command
to `set -e` or to a `&&` chain — the same applies to step 6's `grep -c`. Note that
`git ls-tree HEAD pipecat` is still `cb4e61b0b` — expected here, wrong as a final state; step 15
fixes it.

### Phase C — repair what merged cleanly and is wrong

**Step 8 — C0: the grace-period frame target.** In `api/services/workflow/pipecat_engine.py`,
`_end_call`, the comment-plus-block at merged lines 1370–1386 currently reads:

```python
        # A graceful end waits a moment after the agent's last words. The wait
        # is audio, not a sleep: a run of silence queued on the task travels the
        # pipeline behind whatever the agent is still saying and is played out
        # by the transport at real-time pace, so the EndFrame behind it arrives
        # exactly that long after the speech ends -- a timer started here would
        # run *during* the farewell and add nothing. Skipped when there is no
        # audio (text chat) or the end is an abort.
        if (
            not abort_immediately
            and self._end_call_delay_secs > 0
            and self._audio_config is not None
        ):
            rate = self._audio_config.pipeline_sample_rate
            silence = bytes(int(rate * 2 * self._end_call_delay_secs))  # PCM-16 mono
            await self.task.queue_frame(
                OutputAudioRawFrame(audio=silence, sample_rate=rate, num_channels=1)
            )
```

Replace `await self.task.queue_frame(` with `await self.call_worker.queue_frame(`, and rewrite the
comment so it says *call worker* rather than *task* and records why the position matters. Suggested
comment:

```python
        # A graceful end waits a moment after the agent's last words. The wait
        # is audio, not a sleep: a run of silence queued on the call worker
        # travels the pipeline behind whatever the agent is still saying and is
        # played out by the transport at real-time pace, so the EndFrame behind
        # it arrives exactly that long after the speech ends -- a timer started
        # here would run *during* the farewell and add nothing. It belongs
        # exactly here, between the frame_to_push assignment and the queueing
        # below: cancel_all() above has already emptied the playback tracker's
        # output scopes, so note_output() mismarks nothing, _mute_pipeline gates
        # the caller's input only, and retire_agents returned without awaiting
        # anything (no child agents on a single-agent call). Skipped when there
        # is no audio (text chat) or the end is an abort.
```

**Do not move the block.** **Check:** `grep -n 'self\.task' api/services/workflow/pipecat_engine.py`
returns nothing; `grep -c 'call_worker\.queue_frame' api/services/workflow/pipecat_engine.py` is 2 (it
is 1 in the merged tree); `grep -n 'on the task' api/services/workflow/pipecat_engine.py` returns
nothing.

**Step 9 — C3: the accessor.** In `_create_transition_func` (merged line 419),
`if self._call_disposed:` becomes `if self.is_call_disposed():`. **Check:**
`grep -n 'is_call_disposed()' api/services/workflow/pipecat_engine.py` returns **exactly three lines** —
the new one near 419 and upstream's two inside `queue_speech` (1440, 1463). The definition at 1957 is
`def is_call_disposed(self):` and deliberately does **not** match this pattern; if you see four lines,
something else changed. (v02's check said "three call sites plus the definition", which describes an
output the command cannot produce.)

**Step 10 — Repair `api/tests/test_end_call_delay.py`.** In `_bare_engine`, delete
`engine.task = SimpleNamespace(...)` and make the fixture read:

```python
def _bare_engine(delay: float, sample_rate: int | None):
    """An engine object with only what end_call_with_reason touches."""
    engine = PipecatEngine.__new__(PipecatEngine)
    engine._shutdown_task = None                      # F-8: end_call_with_reason reads it first
    engine._call_disposed = False
    engine.speech_playback = SimpleNamespace(cancel_all=lambda *a, **k: None)  # merged line 1273
    engine._mute_pipeline = False
    engine._gathered_context = {}
    engine._disposition_extraction_service = None
    engine._audio_config = (
        SimpleNamespace(pipeline_sample_rate=sample_rate) if sample_rate else None
    )
    engine._end_call_delay_secs = 0.0
    engine.set_end_call_delay_secs(delay)
    engine.map_disposition = lambda d: d
    engine.record_call_tags = lambda tags=(): None
    engine.perform_final_variable_extraction = AsyncMock()
    engine.refine_call_disposition = lambda *a, **k: None
    engine.retire_agents = AsyncMock()                # merged line 1355
    engine._active_agent = stub_agent_runtime()       # merged line 1361 reads active_agent.is_child
    queued = []
    engine._call_worker = SimpleNamespace(queue_frame=AsyncMock(side_effect=queued.append))
    return engine, queued
```

with `from api.tests.pipecat_test_utils import stub_agent_runtime` added to the imports (the form
sixteen other merged files use — fifteen tests plus `api/tests/conftest.py`, F-10; v04 still said
"twenty" here after correcting F-10 itself). Notes, all verified against the merged `_end_call`: assign
`engine._call_worker`, **not** `engine.call_worker` (the property has a setter that would also poke
`_active_agent.worker`, which is not what the test wants to exercise) and **not** `engine.active_agent`,
which has no setter at all (F-9); `_transfer_coordinator` needs no stub, because it is read with
`self.__dict__.get(...)` and `None` short-circuits; `_agent_visits` needs no stub, because
`self.__dict__.get("_agent_visits")` returns `None` and `stub_agent_runtime()`'s `is_child` is `False`,
so the branch is skipped; the disposition extraction is skipped because
`_disposition_extraction_service is None`, which is also why `_get_otel_context`, `_organization_id`
and `_workflow_run_id` need no stubs. Every assertion in the file stays exactly as written, including
`[OutputAudioRawFrame, EndFrame]` and `len(silence.audio) == 16000 * 2 * 5`, because both frames now
land in the same `queued` list. **Check:** deferred to step 17 — there is no runnable environment yet.

**Step 11 — Repair `api/tests/test_end_node_transition.py`.** Keep
`test_a_transition_after_the_call_is_ending_is_ignored`. Its `_engine` becomes:

```python
def _engine(*, disposed: bool):
    engine = PipecatEngine.__new__(PipecatEngine)
    engine._call_disposed = disposed
    recorder = AsyncMock()
    engine._active_agent = stub_agent_runtime(queue_frame=recorder)   # F-9, F-10
    engine._perform_variable_extraction_if_needed = AsyncMock()
    return engine, recorder
```

with `from api.tests.pipecat_test_utils import stub_agent_runtime` added to the imports. **The fixture
now returns a tuple, so its one surviving call site changes too:** `engine = _engine(disposed=True)`
becomes `engine, recorder = _engine(disposed=True)`, and
`engine.task.queue_frame.assert_not_awaited()  # no second farewell` becomes
`recorder.assert_not_awaited()  # no second farewell`. **The recorder must be held by the test**:
`stub_agent_runtime(queue_frame=X)` puts `X` on the runtime's `worker.queue_frame`, and
`AgentRuntime.queue_frame` delegates to it (F-35), so there is nothing on the engine to assert against.
`_transition(engine, name)` is unchanged and still needs `SimpleNamespace` and `AsyncMock`, so both
imports stay.

Dropped because they no longer exist in the merged engine or are unreachable on the disposed path:
`engine._current_node`, `engine._queued_speech_mute_state`,
`engine._run_transition_variable_extraction_in_background`, `engine._fetch_recording_audio`,
`engine.task`, `engine.end_call_with_reason` and the local `set_node`. Kept: `_active_agent`, because
`_create_transition_func` evaluates `agent = agent or self.active_agent` at factory-call time, before
the inner function runs (F-11), and `_perform_variable_extraction_if_needed`, because the test asserts
it was not awaited. **Delete `test_a_transition_before_the_call_ends_is_unchanged`** (D-13) and add a
module-docstring paragraph saying the happy path is covered by FR-6 on `run_engine_test_pipeline`, not
by a stub. **Check:** deferred to step 17.

**Step 12 — Commit the green checkpoint.** One commit: C0 + C3 + the two fixture repairs. Message first
line `[Round 0014] Queue the end-call grace period on the call worker; 1.47 fixtures`. **Check:**
`git show --stat HEAD` lists exactly `api/services/workflow/pipecat_engine.py`,
`api/tests/test_end_call_delay.py`, `api/tests/test_end_node_transition.py`.

**Step 13 — C1: the call-ending policy.** New fork-owned file `api/services/workflow/call_ending.py`:

```python
"""One object for the two settings that decide how a call ends."""

from dataclasses import dataclass
from typing import Any, Mapping, Optional

from pipecat.frames.frames import OutputAudioRawFrame

from api.schemas.workflow_configurations import (
    DEFAULT_END_CALL_DELAY_SECS,
    DEFAULT_USER_IDLE_MAX_PROMPTS,
)


@dataclass(frozen=True)
class CallEndingPolicy:
    """How long the line stays open after the last words, and how often a quiet
    caller is prompted first.

    The defaults are the *engine's* unset values, not the workflow schema's: an
    engine that nobody configures behaves exactly as it did before this object
    existed (no grace period, one prompt). The schema defaults belong to
    `from_run_configs`, which is the only place a workflow's configuration is read.
    """

    grace_secs: float = 0.0
    max_idle_prompts: int = 1

    @classmethod
    def from_run_configs(cls, run_configs: Mapping[str, Any]) -> "CallEndingPolicy":
        return cls(
            grace_secs=max(
                0.0,
                float(
                    run_configs.get("end_call_delay_secs", DEFAULT_END_CALL_DELAY_SECS)
                    or 0.0
                ),
            ),
            max_idle_prompts=max(
                1,
                int(
                    run_configs.get(
                        "user_idle_max_prompts", DEFAULT_USER_IDLE_MAX_PROMPTS
                    )
                    or 1
                ),
            ),
        )

    def grace_silence_frame(self, audio_config: Any) -> Optional[OutputAudioRawFrame]:
        """The run of silence that keeps the line open, or None when it does not apply."""
        if self.grace_secs <= 0 or audio_config is None:
            return None
        rate = audio_config.pipeline_sample_rate
        return OutputAudioRawFrame(
            audio=bytes(int(rate * 2 * self.grace_secs)),  # PCM-16 mono
            sample_rate=rate,
            num_channels=1,
        )
```

The defaults and the `.get(key, DEFAULT_*)` fallbacks are **not** interchangeable (F-28, D-15):
`from_run_configs` must reproduce merged `run_pipeline.py:962–967` and the setters' clamping at
`pipecat_engine.py:1915,1919` exactly, and the dataclass defaults must reproduce merged
`pipecat_engine.py:248,250` exactly. The PCM arithmetic lives here and nowhere else.

Then, in `api/services/workflow/pipecat_engine.py`: add
`from api.services.workflow.call_ending import CallEndingPolicy` to the imports; replace the
`self._end_call_delay_secs` and `self._user_idle_max_prompts` constructor fields (248, 250, with their
comments at 246–247 and 249) with `self._call_ending_policy = CallEndingPolicy()` and one comment;
replace `set_end_call_delay_secs` (1913–1915) and `set_user_idle_max_prompts` (1917–1919) with one
`set_call_ending_policy(self, policy: CallEndingPolicy)`; change `create_user_idle_handler`'s body
(1578–1580) from `engine_callbacks.create_user_idle_handler(self, max_prompts=self._user_idle_max_prompts)`
to `… max_prompts=self._call_ending_policy.max_idle_prompts`; and reduce the `_end_call` block from
step 8 to:

```python
        if not abort_immediately:
            silence = self._call_ending_policy.grace_silence_frame(self._audio_config)
            if silence is not None:
                await self.call_worker.queue_frame(silence)
```

keeping (and trimming) the comment from step 8. **`OutputAudioRawFrame` becomes unused in
`pipecat_engine.py` — drop it from the `from pipecat.frames.frames import (…)` block at line 19.**
This is not "or ruff will flag it", as v03 had it: **nothing in this round runs ruff** (D-11 skips S2
and `./scripts/format.sh`, and ruff is not even installed — §0), so a leftover import would simply
ship. It is verified to be the last use: in the merged tree `OutputAudioRawFrame` appears exactly
twice in the file, the import at 19 and the construction at 1385, and step 13 moves the construction
into `call_ending.py`.

In `api/services/pipecat/run_pipeline.py`, replace the two setter calls (962–967) and the two `DEFAULT_*`
imports (12–13, the only two uses in the file) with
`engine.set_call_ending_policy(CallEndingPolicy.from_run_configs(run_configs))`, adding
`from api.services.workflow.call_ending import CallEndingPolicy`.

`api/schemas/workflow_configurations.py` is unchanged — the two flat keys stay, because that is
upstream's shape and what the UI and the saved workflow definitions already carry.
`api/services/workflow/pipecat_engine_callbacks.py` is unchanged — `UserIdleHandler`'s signature does
not move. **`api/tests/test_user_idle_prompts.py` is unchanged** (F-29): it constructs `UserIdleHandler`
directly and never touches the engine. Move only `api/tests/test_end_call_delay.py` onto the policy —
`engine._call_ending_policy = CallEndingPolicy(grace_secs=delay)` in place of the two setter lines; the
assertions do not change.

This commit must be **behaviour-preserving**: same clamping, same defaults, same frame, same placement.
Commit separately, first line
`[Round 0014] One call-ending policy behind the grace period and the idle prompts`.
**Check:** `git show --stat HEAD` lists exactly `api/services/workflow/call_ending.py`,
`api/services/workflow/pipecat_engine.py`, `api/services/pipecat/run_pipeline.py` and
`api/tests/test_end_call_delay.py`;
`grep -rn --exclude-dir=__pycache__ '_end_call_delay_secs\|_user_idle_max_prompts' api/`
returns nothing — **the `--exclude-dir` is not optional here**: step 7 compiled `api/`, and the stale
`pipecat_engine.cpython-312.pyc` still carries both attribute names, so without it GNU grep answers
"binary file matches" on a perfectly correct edit (F-50). (Verified exhaustive: in the merged tree those two patterns occur in exactly the four
files this step touches, at `run_pipeline.py:962,965`, `pipecat_engine.py:247,248,250,1379,1383,1579,1913,1915,1917,1919`
and `test_end_call_delay.py:36,37` — note the pattern also matches `set_end_call_delay_secs`, which is
why the setters must go too); and `grep -n OutputAudioRawFrame api/services/workflow/pipecat_engine.py`
returns nothing.

**Blast radius, checked:** only three merged test files construct an engine with
`PipecatEngine.__new__` — `test_end_call_delay.py`, `test_end_node_transition.py` (both ours, both
already rewritten) and `test_mcp_integration.py`, which never calls `_end_call`. Every other test that
reaches `_end_call` or `end_call_with_reason` either builds a real `PipecatEngine(...)` (so
`_call_ending_policy` is set by the constructor) or stubs the method on a `SimpleNamespace`. So no
upstream test breaks on the new attribute.

**Step 13b — Remove the knowledge-base HNSW patch (D-18).** Code, model change and test out; the three
migration files stay (F-38). After the rebase those three code files differ from upstream only by our
patch (F-39), so the removal is a restore.

**First the precondition, and it is not optional.** The check v03 gave after the restore
(`git diff upstream/main -- <the three>` prints nothing) is true *because of* the `git checkout` that
precedes it; it cannot tell you that the checkout also threw away a later fork change to one of those
files. The statement that has to hold is about the history, and it must be tested **before** anything
is overwritten:

```bash
git log --oneline upstream/main..HEAD -- \
    api/constants.py api/db/knowledge_base_client.py api/db/models.py
# must print exactly ONE commit: the replayed "[Round 0004] Fix knowledge base retrieval
# losing half its results" (82fc5d46 before the rebase; a new SHA after it).
```

Verified in the replayed tree: one commit, and `git diff --stat upstream/main <replayed> -- <the three>`
is `3 files changed, 36 insertions(+), 6 deletions(-)`. If that log prints two commits, stop: the
restore would silently delete something else and this step needs re-planning. Then:

```bash
git checkout upstream/main -- api/constants.py api/db/knowledge_base_client.py api/db/models.py
git rm api/tests/test_knowledge_base_vector_index.py
```

Do **not** touch anything under `api/alembic/versions/`: `b3d7c1a95e42_kb_chunks_hnsw_index.py`,
`8295ed5886f9_merge_kb_hnsw_index_with_upstream_.py` and
`4d92a91182ff_merge_shuwa_branch_with_upstream_pre_.py` all stay exactly as they are, because
`8295ed5886f9` names `b3d7c1a95e42` as a parent, `4d92a91182ff` descends from it, and the production
database is stamped at `4d92a91182ff`. Do **not** touch the Round 0004 records under `agent/` either.

Commit separately, first line
`[Round 0014] Drop the knowledge-base HNSW patch; the migration stays`. The message body must say:
that no exposed agent uses a knowledge base (only workflow 12 does, and it is not exposed — F-40); that
the migration files are kept because the live stamp's ancestry references them, so deleting them would
break `alembic upgrade head` at container start; that the HNSW index therefore remains in the database
while `api/db/models.py` goes back to declaring IVFFlat, so a future autogenerate must not be accepted
blindly; and that the one-line recovery if a large knowledge base is ever loaded is
`DROP INDEX ix_kb_chunks_embedding_hnsw;`.

**Check, five parts** (the precondition above is a sixth, run earlier):
(i) `git diff upstream/main -- api/constants.py api/db/knowledge_base_client.py api/db/models.py`
prints **nothing** — exact upstream parity. On its own this only proves the checkout ran; it is the
precondition above that makes it mean "removed our patch and nothing else";
(ii) `grep -rn --exclude-dir=__pycache__ 'KB_HNSW_EF_SEARCH\|ix_kb_chunks_embedding_hnsw' api/`
returns only `api/alembic/versions/b3d7c1a95e42_kb_chunks_hnsw_index.py` — again the `--exclude-dir`
is load-bearing, because step 7's `compileall` left `api/__pycache__/constants.cpython-312.pyc`
carrying `KB_HNSW_EF_SEARCH` (F-50), and this check's own `compileall` in part (v) runs after it;
(iii) `ls api/alembic/versions/b3d7c1a95e42_kb_chunks_hnsw_index.py api/alembic/versions/8295ed5886f9_merge_kb_hnsw_index_with_upstream_.py`
still succeeds;
(iv) the `ast` head parse over `api/alembic/versions/` still reports the same two heads
(`3a7b91c5d402`, `4d92a91182ff`) as before this step — the removal must not move the graph;
(v) `git show --stat HEAD` lists exactly `api/constants.py`, `api/db/knowledge_base_client.py`,
`api/db/models.py` and the deleted `api/tests/test_knowledge_base_vector_index.py`;
`python3 -m compileall -q api/` is clean.

### Phase D — alembic

**Step 14 — The third merge revision.** Two routes; pick one.

*Hand-written (no venv needed, so it can be done here).* Generate an id and confirm it is free:

```bash
REV=$(python3 -c "import uuid; print(uuid.uuid4().hex[:12])")
grep -rl --exclude-dir=__pycache__ "$REV" api/alembic/versions/ ; echo "free if the line above printed nothing: $REV"
```

Create `api/alembic/versions/${REV}_merge_shuwa_branch_with_upstream_1_47.py` modelled on
`api/alembic/versions/4d92a91182ff_merge_shuwa_branch_with_upstream_pre_.py` — same layout, same
imports, `revision: str = "<REV>"`,
`down_revision: Union[str, Sequence[str], None] = ("4d92a91182ff", "3a7b91c5d402")`,
`branch_labels`/`depends_on` `= None`, empty `upgrade()` and `downgrade()`, and a docstring naming the
two heads, the branch point (`f3a1c47b9e02`, from which both `4d92a91182ff` and upstream's
`c4e21b7f80a9 → 6d7b40a9c2e1 → 3a7b91c5d402` chain descend), and the reason this is a merge and not a
re-parent (F-14, with the live stamp `4d92a91182ff` named). Worth a sentence too: `4d92a91182ff`'s own
ancestry still runs through the knowledge-base revision `b3d7c1a95e42` even though step 13b removed
that feature's code (D-18) — the migration is history, not a live feature.

*Generated (needs step 16 first, so if you take this route move the whole step to just after 16).* From
the **repository root** (F-36): `alembic -c api/alembic.ini merge -m "merge shuwa branch with upstream 1.47" 4d92a91182ff 3a7b91c5d402`,
then add the docstring by hand. `merge` does not load `env.py` and needs no database.

**Check:** re-run the head computation over `api/alembic/versions/` — an `ast`-based parse, not a
regex, because `4d8e9b2a3c5f`'s `down_revision` is a multi-line tuple (F-13) — and get exactly one
head, the new revision. Confirmed formally at step 17 with `alembic heads`.

### Phase E — pipecat

**Step 15 — Rebase the pipecat fork onto 1.10, on the new stable branch, and re-record the pointer.**
The branch is `shuwa-main` and it never gets renamed again (D-19).

```bash
# Both SHAs are derived, not quoted (F-45). Run these from the superproject root:
NEW=$(git ls-tree upstream/main pipecat | awk '{print $3}')   # 4e6abbc3… : what dograh 1.47 pins
OLD=$(git ls-tree f729684e   pipecat | awk '{print $3}')      # 6ad4d4f3… : what 1.46 pinned
echo "$NEW $OLD"    # sanity: 4e6abbc3aea0cb043e272e9b7f9a95c9296741ff 6ad4d4f33628d716307e8769b2ae559c48ccedab
git -C pipecat checkout -b shuwa-main shuwa-0.0.8
git -C pipecat rebase --onto "$NEW" "$OLD" shuwa-main
```

The fetch that used to open this step has moved to step 1, where it belongs (F-44): `$NEW` is
reachable from no ref until that fetch has run, and the rebase must not be the thing that discovers a
dead network. The target is the **pinned** commit, deliberately, not `upstream/main` in the submodule —
`dograh-hq/pipecat`'s `main` may have moved on, and what we want is the pipecat the 1.47 api code was
tested against.

**The rebase replays two commits, and it reaches `c7f0929ba` first.** v03 described them in the
opposite order, which is a good way to `--skip` the wrong one.

*Stop 1, `c7f0929ba` (minimax) — resolve.* Resolve `src/pipecat/services/minimax/tts.py` by keeping upstream's error handling
(`classify_http_status_code`, `_base_resp_error`, `_trailing_base_resp_error`) and re-applying **only**
three things:

1. `self._base_url = f"{base_url}?GroupId={group_id}" if group_id else base_url` (upstream line 399),
   with its three-line comment about the international endpoint and "1004 token not match group";
2. `pronunciation_dict` — the `MiniMaxTTSSettings` field
   (`pronunciation_dict: list[str] | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)`), its
   three docstring lines, its `pronunciation_dict=None` entry in the default settings (beside
   `language_boost=None`, upstream line 332), and the payload guard
   `if isinstance(self._settings.pronunciation_dict, list) and self._settings.pronunciation_dict: payload["pronunciation_dict"] = {"tone": self._settings.pronunciation_dict}`
   with its two-line comment;
3. `body = (await response.text())[:500]` folded into the non-200 `error_message` (upstream line 492),
   keeping upstream's `logger.error(error_message)` and `category=classify_http_status_code(response.status)`.

Delete `_describe_empty_response`, `produced_audio` and the `head` buffer. `import json` is upstream's
own at line 13, so nothing needs cleaning up after that deletion. Reword the commit message to drop its
third paragraph — the one beginning "A rejected request answers HTTP 200 with the verdict in
`base_resp`…", which is the error-recovery behaviour upstream now owns.

**The commit message must actually change, and an agent with no TTY must not try to do it by letting
an editor open.** Unlike steps 5 and 6, finishing this commit under a bare `git rebase --continue`
hands control to `$GIT_EDITOR`, which in a non-interactive session is either absent (git errors) or
`vi` (the step hangs); and under `GIT_EDITOR=true` the stale third paragraph is committed silently.
So write the replacement message to a file **now**, continue non-interactively, and amend **after the
whole rebase has finished** — not between the two stops, because at stop 2 the index carries unmerged
entries and `git commit --amend` refuses outright:

```bash
cat > /tmp/r14-minimax-msg.txt <<'MSG'
minimax: optional GroupId and pronunciation dictionary

MiniMax's international endpoint (api.minimax.io) binds the group to the API key
and rejects a GroupId parameter with "1004 token not match group", so the query
parameter is now appended only when a group id is configured.

Adds `pronunciation_dict` to the settings, sent as {"tone": [...]}, which is how
Japanese readings are corrected -- the API otherwise misreads counter expressions
such as 11玉.

A non-200 response now carries the response body in the ErrorFrame message. The
HTTP-200 rejection this commit also used to decode by hand is handled upstream
since pipecat 1.10, so that part is dropped.
MSG
git -C pipecat add src/pipecat/services/minimax/tts.py   # the resolution; --continue refuses without it
GIT_EDITOR=true git -C pipecat rebase --continue         # lands at stop 2, below
```

The amend is the first thing to run once stop 2 has been skipped and the rebase reports success:

```bash
git -C pipecat commit --amend -F /tmp/r14-minimax-msg.txt   # HEAD is the minimax commit
```

The message above is deliberately free of the string `base_resp` — including inside
`_base_resp_error` — because check (b) below greps for exactly that.

*Stop 2, `cb4e61b0b` (openai deferral) — skip.* `git -C pipecat rebase --skip`, recording in the round
summary that upstream's `4f7aea2f2` supersedes it and that our test never exercised the patched line
(F-15). The rebase finishes here; run the `commit --amend -F /tmp/r14-minimax-msg.txt` from stop 1
immediately afterwards, before anything else, so no later command is done on a commit whose message
still describes behaviour this round dropped.

Verified: with `cb4e61b0b` skipped, the only file left in conflict across the whole rebase is
`src/pipecat/services/minimax/tts.py`
(`git -C pipecat merge-tree --write-tree --name-only --merge-base=6ad4d4f3 4e6abbc3 c7f0929ba`).

Then retire the old branch name and re-record the pointer:

```bash
git -C pipecat checkout shuwa-main                  # no-op if the rebase left you there
git -C pipecat rev-parse archive/pre-rebase-round-0014   # must print cb4e61b0b… (step 2)
git -C pipecat branch -D shuwa-0.0.8                # only after the line above printed cb4e61b0b
sed -i 's/branch = shuwa-0\.0\.8/branch = shuwa-main/' .gitmodules
git add pipecat .gitmodules
```

**Checks, all six:**
(a) `git -C pipecat diff 4e6abbc3 -- src/pipecat/services/minimax/tts.py` shows exactly those three
deltas and nothing else — this is the one place a behaviour can be lost silently, because
`api/tests/test_minimax_japanese.py` covers the api-side parsing and not the pipecat-side payload.
This one is a judgement, so it gets a mechanical companion:
(a2) **`git -C pipecat diff --name-only 4e6abbc3..HEAD` prints exactly one path,
`src/pipecat/services/minimax/tts.py`.** v03 had no check that `src/pipecat/services/openai/base_llm.py`
and `tests/test_openai_llm_function_call_deferral.py` really came back to upstream after the `--skip` —
check (b)'s "one commit" does not say what that commit touches. Pair it with
`git -C pipecat diff --shortstat 4e6abbc3..HEAD` and read the line count against the three deltas;
(b) `git -C pipecat log --oneline 4e6abbc3..HEAD` is one commit, and its message no longer contains
`base_resp`;
(c) **the ancestry guard**
`git -C pipecat merge-base --is-ancestor 4e6abbc3 $(git -C pipecat rev-parse HEAD)` must exit 0 — note
the `-C pipecat` on `merge-base` as well as on `rev-parse`; run from the superproject it fails, because
`4e6abbc3` is not an object there;
(d) the staged gitlink has moved: `git ls-files -s pipecat` (the **index**, not `git ls-tree HEAD`,
which still shows `cb4e61b0b` because nothing has been committed yet) shows the rebased commit, and
`git diff --cached --submodule=short pipecat` shows `cb4e61b0b…` → the new SHA;
(e) `git -C pipecat branch` lists `main`, `shuwa-main` and `archive/pre-rebase-round-0014` (plus the
older `archive/pre-rebase-round-{0006,0009}`) and **not** `shuwa-0.0.8`; `git diff --cached .gitmodules`
shows the one-line branch change. `pipecat-1.10-target` (step 2) may stay; it is local-only and step 21
does not push it.
Do not build anything until (a2), (c), (d) and (e) pass.

**If the pipecat rebase goes wrong**, `git -C pipecat rebase --abort` returns the submodule to
`shuwa-main` at `cb4e61b0b`; `git -C pipecat branch -D shuwa-main` then returns it to exactly the
state step 15 started from, with `shuwa-0.0.8` still present. Do this before attempting anything in
§6 — see the note there.

### Phase F — environment, then the first test run

**Step 16 — S1, the venv, the throwaway services, and `api/.env.test`.**

*S1.* Add `anthropic` to the extras list in `scripts/setup_requirements.sh` (the
`pipecat_install_args=(-e './pipecat[…]')` array, line 83) and in `scripts/setup_requirements.ps1`
(`$PipecatInstallArgs`, line 63), matching `api/Dockerfile:40`, which already has it first in the list.
The extra exists in pipecat 1.10 (`4e6abbc3:pyproject.toml:70`).

*The venv.* `setup_requirements.sh` installs into whichever interpreter is active, so create and
activate one first (F-30):

```bash
python3.12 -m venv venv
source venv/bin/activate
./scripts/setup_requirements.sh --dev          # --dev also skips `git submodule update`, which is
                                               # what we want: the submodule is on the new branch
```

The script curl-installs `uv` if it is missing — it is missing here — so this step needs network.
`venv/` is ignored by both `.gitignore` and `.dockerignore`, so it neither dirties `check-src` nor
enters the image build context (F-42).

*Throwaway Postgres and Redis.* `docker-compose-local.yaml` cannot be used: it publishes 5432, 6379,
9000 and 9001, all of which the live shuwa stack already holds (F-30). Nor should `api/.env.test` point
at the live server, because `api/conftest.py` opens an admin connection to the database named
`postgres`, which on this host *is* production. Use two disposable containers on free ports (55432,
56379 and 59000 were confirmed free):

```bash
docker run -d --name dograh-test-pg \
  -e POSTGRES_PASSWORD=postgres -p 127.0.0.1:55432:5432 pgvector/pgvector:pg17
docker run -d --name dograh-test-redis \
  -p 127.0.0.1:56379:6379 redis:7 --requirepass redissecret
```

(`pgvector/pgvector:pg17` is what `docker-compose-local.yaml` uses; the schema needs the extension —
`dc33eef8dabe_add_document_tables.py` runs `CREATE EXTENSION`.) Remove them with
`docker rm -f dograh-test-pg dograh-test-redis` when the round is done.

*`api/.env.test`.* Copy `api/.env.test.example` and repoint the two URLs (the file is gitignored —
`.gitignore` ignores `.env*` and only un-ignores `.env.test.example`):

```
ENVIRONMENT="test"
LOG_LEVEL="DEBUG"
UI_APP_URL=http://localhost:3000
DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:55432/test_db"
REDIS_URL="redis://:redissecret@localhost:56379/0"
DOGRAH_DEVOPS_SECRET="test-dograh-devops-secret"
MINIO_PUBLIC_ENDPOINT=http://localhost:59000
```

Do not create `test_db` by hand: `api/conftest.py`'s session fixture creates it
(`CREATE DATABASE "test_db" TEMPLATE template0`) and runs `alembic upgrade head` on it once per
session — which is also how the step-14 merge revision gets exercised, and sixteen merged test files
use those fixtures so the session fixture really runs. **OPEN, but narrowed to "probably not":** no
file under `api/tests/` references `minio`, `MINIO`, `boto3`, `s3_client`, `aioboto3` or `Minio(` —
the only modules that talk to object storage are `api/services/filesystem/{minio,s3}.py` and no test
imports them, so do **not** start a MinIO by reflex. If collection or a test nevertheless demands S3
(`api/tests/test_md_document_upload.py` is the one worth watching), add
`docker run -d --name dograh-test-minio -p 127.0.0.1:59000:9000 -p 127.0.0.1:59001:9001 -e MINIO_ROOT_USER=minioadmin -e MINIO_ROOT_PASSWORD=minioadmin quay.io/minio/minio server /data --console-address ":9001"`
and the matching credentials; otherwise leave it out. Note for step 20: `api/.env.test` is **not** in
`.dockerignore` and `api/Dockerfile:143` copies `./api` wholesale, so this file would ride into the api
image (F-42) — step 20 moves it aside first.

**Check:** `source venv/bin/activate && python -c "import anthropic, api.services.pipecat.service_factory"`
succeeds, and `python -c "from pipecat.services.openai.live import events"` succeeds — the second proves
the gitlink from step 15 is really what the environment installed (F-20). Both containers answer:
`pg_isready -h 127.0.0.1 -p 55432` and, because `redis-cli` is not installed on this host (F-43),
`docker exec dograh-test-redis redis-cli -a redissecret ping`.

**Step 17 — Run the suite for the first time.**
`source venv/bin/activate && python -m pytest api/tests/`. (`api/conftest.py:24–25` `load_dotenv`s
`api/.env.test` itself, so no `set -a && source` is needed; doing it anyway is harmless.)
**Check:** green. Anything red here is either a real merge problem or a step-10/11/13/13b mistake; it is
*not* the `self.task` bug (step 8 fixed it), not the `anthropic` import (step 16 fixed it) and not
`pipecat.services.openai.live` (step 15 fixed it) — those three were the predictable false alarms and
ordering has eliminated them. `api/tests/test_knowledge_base_vector_index.py` is gone (step 13b), so it
cannot appear in the run at all. **OPEN:** upstream's suite has never been run in this environment, so
we do not know it is green at `17abfb5e` alone. If a test fails in a file that is not one of our 89
(`git diff --name-only upstream/main..HEAD`) and does not import anything we changed, check it against
upstream before debugging: `git stash` is not enough — use a scratch worktree. Three things v03 left
implicit and each of which makes the triage fail on its own:

```bash
git worktree add /tmp/up17 upstream/main
cp api/.env.test /tmp/up17/api/.env.test   # gitignored, so it does NOT travel with the worktree,
                                           # and api/conftest.py load_dotenv()s it by path
( cd /tmp/up17 && source /rekt-data/pwc-deploy/shuwa/dograh-shuwa/venv/bin/activate \
  && python -m pytest api/tests/<the one file> )
git worktree remove /tmp/up17              # when done
```

The worktree's `pipecat` directory is empty (submodules are not populated), which does not matter:
`pipecat` is installed **editable** into the venv from the main checkout's path, so the triage run is
"upstream api code against our rebased pipecat". That is the right comparison for "did our rebase
break this", and it is worth saying out loud in the round summary if a failure is triaged this way.
Two other reasons a test can fail here without the rebase being at fault: the venv is Python 3.12
while the image is 3.13 (§0), and this environment has never run upstream's suite at all. Do not spend
the round chasing a pre-existing upstream failure.
Also run, from the repository root, `alembic -c api/alembic.ini heads` and require exactly one
revision, the one from step 14, and `alembic -c api/alembic.ini history --verbose | head -30` to see it
listed with both parents.

### Phase G — version, round log, commit

**Step 18 — Version bump and the `stability` note (D-20).** `api/shuwa_version.py:24`:
`SHUWA_VERSION = "shuwa-0.0.9"`. Per `AGENTS.md` this is the only *code* file that carries the number —
the UI reads it from `/health`, and `api/pyproject.toml` is upstream's, now `1.47.0`.

Then, in `api/services/configuration/registry.py` at the `stability` field (**merged line 1239** —
1165 is the pre-rebase line, F-27), keep `default=1.0` and add a sentence to the field description
recording that upstream hardcodes 0.8 on the ElevenLabs WebSocket path and our default is 1.0, so
every non-v3 workflow that never opened this field runs steadier than an upstream deployment would.

**Check, three parts:**
(i) `grep -n SHUWA_VERSION api/shuwa_version.py` shows `shuwa-0.0.9` (the test below only checks the
*shape*, so this direct check is the one that proves the bump);
(ii) `source venv/bin/activate && python -m pytest api/tests/test_shuwa_version.py` passes — it
asserts `shuwa-<major>.<minor>.<patch>` and that `HealthResponse` carries the three fields (it is a
pure unit test: it imports `api.routes.main` and reloads `api.shuwa_version` under `monkeypatch`, and
needs no server);
(iii) the whole-tree sweep, in the form that actually filters (F-37 — v02's `grep -v '^\./agent/'`
matched nothing, because grep prints these paths without a `./` prefix):

```bash
grep -rn 'shuwa-0\.0\.8' --exclude-dir=.git --exclude-dir=node_modules \
     --exclude-dir=pipecat --exclude-dir=agent --exclude-dir=__pycache__ \
     --exclude-dir=venv .
```

must return **nothing**. `--exclude-dir=__pycache__` is there for F-50 —
`api/__pycache__/shuwa_version.cpython-312.pyc` carries the old string until something re-imports the
module, and whether check (ii) above happens to have done so is not something a check should depend
on — and `--exclude-dir=venv` because step 16 built one inside the tree. Before steps 15/18/19 it
returns exactly three lines:
`api/shuwa_version.py:24`, `.gitmodules:4` and `AGENTS.md:158`. Step 15 fixes `.gitmodules`, step 18
fixes `api/shuwa_version.py`, and step 19 fixes `AGENTS.md`.

**Step 19 — `AGENTS.md`, the round log, and the commit.**

*`AGENTS.md`, hunk 1 — the pipecat submodule section (D-19).* Rewrite the opening sentences of
*The `pipecat` submodule* so they state the stable name and drop the rename convention. Replace the
text from "We carry patches to pipecat," (line 157) up to and including "…renames it to its own
version (local and remote)." — which ends **mid-line** at 160 — and **keep the sentence that follows
it**, "Inside the submodule, `origin` is the fork (fetch and push) and `upstream` is the read-only
`dograh-hq` repository that bumps come from:", because it introduces the remotes code block below.
Edit by sentence, not by line range. Suggested text:

```markdown
We carry patches to pipecat, so `.gitmodules` points at **our fork**,
`git@github.com:deepera/pipecat.git`, on branch `shuwa-main`. The name is **stable**: it does
not change when the patches are rebased onto a new upstream pipecat. What identifies the
pipecat a build used is the SHA the superproject records, reported as `PIPECAT_COMMIT` on the
Platform Settings page — not the branch name. (Before Round 0014 the branch was renamed to the
dograh-shuwa version of every round that touched pipecat; `shuwa-0.0.8` was the last of those.)
Each rebase leaves its predecessor behind as `archive/pre-rebase-round-NNNN`, locally and on the
fork, and those refs are **never deleted**: already-pushed superproject commits reach their
pipecat SHA only through them.
```

*`AGENTS.md`, hunk 2 — a new section recording the `stability` divergence (D-20).* Add it after
*The fork's version* and before *Agent Log Mechanism* (the file's other top-level sections are `#`,
so this one is too):

```markdown
# Deliberate divergences from upstream defaults

Settings where the fork ships a different default from upstream's. Each one changes behaviour for
every workflow that never touched the field, so a rebase must re-decide it rather than silently
take upstream's value back.

| Setting | Upstream | Ours | Since | Why |
|---|---|---|---|---|
| ElevenLabs `stability` — `api/services/configuration/registry.py`, applied in `api/services/pipecat/service_factory.py` | `0.8`, hardcoded on the WebSocket path | a configurable field, `default=1.0` | Round 0007 | Eleven v3 honours three discrete values, and the deployed agents were tuned by ear at 1.0. Re-confirmed in Round 0014: going back to 0.8 would change the voice of every agent tuned since Round 0007, so non-v3 models run steadier here than on an upstream deployment. |
```

*The log.* Write `agent/logs/2026-09-14/Round-0014/session.md` (the directory already exists; keep the
user's prompts verbatim) and `summary.md`. The summary must record, at minimum: the three conflict
resolutions and the two exact dependency-array lines; that the grace-period hunk was a silent breakage
rather than a conflict, and why; that `retire_agents(drain=True)` does nothing for single-agent calls;
that our `_call_disposed` guard now suppresses the *transition itself* — the node change, the variable
extraction and the follow-up LLM turn — while upstream's `queue_speech` already refuses transition
*speech* after disposal, and that the guard does not cover the new agent-transfer or answer-supervisor
paths (latent, since we do not use transfer); why `cb4e61b0b` was retired; the three MiniMax deltas we
still carry; the three user decisions (D-18, D-19, D-20) in the user's own terms; **the knowledge-base
removal in full — code out, migrations kept, why deleting them would break container start-up, the
HNSW index left in the database, the model now declaring IVFFlat again, and the
`DROP INDEX ix_kb_chunks_embedding_hnsw;` recovery**; the deleted happy-path transition test and FR-6;
the three misordered import blocks left uncleaned; and the test-environment recipe from step 16, since
nothing in the repository records it.

*The commit.* One commit, sweeping steps 14, 15, 16 and 18 together with `AGENTS.md`, this plan, the
reviews and the log:
`[Round 0014] Rebase onto upstream 1.47 and pipecat 1.10; retire the openai deferral patch; shuwa-0.0.9`.
Then create `agent/logs/<today UTC>/Round-0015/` with an empty `session.md`.

**Check:** `git show --stat HEAD` lists `AGENTS.md`, `.gitmodules`, `pipecat`,
`api/alembic/versions/<rev>_merge_shuwa_branch_with_upstream_1_47.py`, `api/shuwa_version.py`,
`api/services/configuration/registry.py`, `scripts/setup_requirements.sh`,
`scripts/setup_requirements.ps1`, `agent/logs/2026-09-14/Round-0014/*` (including the
`baseline/` bodies, `health-before.json` and `summarize_text_chat.py` from step 3b) and **every
untracked path under `agent/plans/` and `agent/reviews/`** — today that is `agent/plans/2026-09-18/*`,
`agent/plans/2026-09-19/*` and `agent/reviews/2026-09-18/*`, but a later review iteration may add
`agent/reviews/2026-09-19/*`, so enumerate with `git status --porcelain agent/` rather than copying
this list — and nothing else. (Plans and reviews are
durable records committed with the round; `AGENTS.md` says so and `82fc5d46` is the precedent — F-41.
v02's step 19 left them out, which would have left the tree permanently untracked-dirty.)
`git log --oneline -5` shows the four round commits on top of the replayed `dfa8cd83'`.
`git status --porcelain` is clean apart from the new empty Round-0015 directory and the ignored
`venv/`, `api/.env.test` and `__pycache__`.

### Phase H — build, deploy, workspace

**Step 20 — Build, then dump, then recreate.** Three moves, in this order, and the order is the
point: **build first** (a build failure then costs nothing in production), **dump immediately before
the recreate** (§6's dump is the only artefact of this round a `git reset` cannot reproduce, and the
live stack keeps taking calls while the api image builds — a dump taken before a twenty-minute build
loses every row written during it), **recreate last**.

```bash
mv api/.env.test /tmp/round-0014-env.test   # F-42: not in .dockerignore, would ship in the image
cd /rekt-data/pwc-deploy/shuwa/deploy/shuwa
make build-api build-ui                     # check-src + the SHUWA_COMMIT/PIPECAT_COMMIT args
docker exec shuwa-postgres-1 pg_dump -U postgres -d postgres -Fc \
  > /tmp/round-0014-pre-1.47.dump           # §6: the last moment before the alembic upgrade
docker compose --profile turn up -d api ui  # the api container's CMD runs `alembic upgrade head`
```

This is `make build` taken apart, not replaced: `build: build-api build-ui` followed by
`docker compose --profile turn up -d api ui` (F-33) is exactly the three commands above with the dump
missing from the middle. Both halves still run `check-src` and still pass the provenance args, which
is the whole reason not to substitute a bare `docker build`: Docker silently discards a `--build-arg`
whose `ARG` the Dockerfile does not declare, and the Makefile is what supplies them.

`make build-ui` is also the round's **type-check**: `ui/next.config.ts` sets no
`typescript.ignoreBuildErrors`, so `next build` inside the image fails on a surviving
`provisionalVadPauseSecs` with TS2304 (F-51). Step 7's identifier grep is the early warning; this is
the proof. Put `api/.env.test` back afterwards if more test runs are wanted. Give the api container a
few seconds before curling `/health` — it runs `alembic upgrade head` first. The rest of the smoke is
§5. **Check:** `/health` reports
`shuwa_version: shuwa-0.0.9`, a `shuwa_commit` **without** a `-dirty` suffix, and a `pipecat_commit`
equal to `git -C /rekt-data/pwc-deploy/shuwa/dograh-shuwa/pipecat rev-parse HEAD`; `unknown` means the
build bypassed the Makefile.

**Housekeeping after the smoke.** §5's "after" transcripts, `after/health-after.json` and the
`/health` diff land *after* step 19's commit, so they are untracked when the round otherwise looks
finished. Commit them — `agent/logs/2026-09-14/Round-0014/after/**` plus the saved comparison output —
as a **fifth, small follow-up commit**, first line
`[Round 0014] Round 0014 acceptance evidence: post-deploy transcripts and /health`. **Do not amend
step 19's commit to hold them**, for two reasons: `AGENTS.md` (*Git Workflow*) says "Do not amend
commits unless explicitly asked", and the api image built at step 20 carries step 19's SHA as the
`SHUWA_COMMIT` build argument, so an amend leaves the running deployment reporting a `shuwa_commit`
that no longer exists in the repository — the exact provenance failure `/health` exists to prevent.
A round whose acceptance evidence is only in the shell scrollback is not evidence.

**Step 21 — The workspace repository, and the gated pushes.** In `/rekt-data/pwc-deploy/shuwa` (a
different repo with its own `AGENTS.md`): bump the `dograh-shuwa` submodule pin, and separately change
`deploy/shuwa/docker-compose.yaml:62` from `image: minio/minio` to `image: quay.io/minio/minio`,
matching upstream's `5990e413` — Docker Hub no longer receives new MinIO releases.

**Do not push anything in this round.** When the user authorizes pushes, the order is forced and each
must land before the next:

1. `pipecat`: push `archive/pre-rebase-round-0014`; push `shuwa-main`; then retire
   `origin/shuwa-0.0.8` rather than losing the commit (F-18). Since the archive branch and the old
   branch are the same commit, "rename" here means: the archive push already makes `cb4e61b0b`
   reachable under the new name, so the last operation is simply
   `git -C pipecat push origin :shuwa-0.0.8`, and only after the archive ref is confirmed on the remote.
2. `dograh-shuwa`: push `archive/pre-rebase-round-0014` **first** (F-19 — `dfa8cd83` is currently
   reachable only from `origin/shuwa-current`, and the workspace superproject pins it), then
   force-update `shuwa-current`. Leave `origin/shuwa-main` (at `dfd71e7b`) alone.
3. The workspace superproject commit recording the new `dograh-shuwa` SHA, pushed last.

**Check after each:** `git ls-tree HEAD <submodule>` equals `git -C <submodule> rev-parse HEAD`, and
`git ls-remote origin <sha>`-style resolution succeeds (for a commit not at a branch tip, confirm by
fetching the archive ref into a scratch clone). The workspace `AGENTS.md` says to re-check the pins
after any submodule commit is amended or re-created, and this round re-creates sixteen plus one.

## 5. Tests and verification

**Environment.** Built at step 16: a `python3.12` venv, `./scripts/setup_requirements.sh --dev` **with
S1 applied** and **after** the pipecat pointer is correct, plus the two throwaway containers and
`api/.env.test`. None of it exists in this checkout today, and the documented route
(`docker-compose-local.yaml`) collides with the live stack — see F-30. This is a prerequisite, not an
afterthought.

**The full backend suite.** `source venv/bin/activate && python -m pytest api/tests/`. The whole suite,
not a subset: upstream added roughly thirty test files in this window (agent transfer, answer
supervisor, campaign capacity, observability metrics, the realtime wrappers), and a partial run would
not catch a merge that broke one of them. See step 17's OPEN note about triaging a failure against
upstream before assuming the rebase caused it.

**Our own tests, named.** Seven files, not eight — `api/tests/test_knowledge_base_vector_index.py` is
deleted at step 13b:

```
python -m pytest api/tests/test_shuwa_version.py api/tests/test_anthropic_llm_provider.py \
  api/tests/test_minimax_japanese.py api/tests/test_elevenlabs_v3_transport.py \
  api/tests/test_end_call_delay.py api/tests/test_end_node_transition.py \
  api/tests/test_user_idle_prompts.py
```

plus `ui/src/lib/version.test.ts` on the UI side (all eight files verified present in the merged tree).
Expected shape: `test_end_call_delay` and `test_end_node_transition` fail before steps 10–11 and pass
after; `test_user_idle_prompts` passes unchanged throughout, including across step 13 (F-12, F-29);
`test_shuwa_version` must be run *after* step 18. Note the causality the rebase plan got backwards: the
fixture failure in `test_end_call_delay` is a *symptom* of the production hunk at step 8, so fix the
hunk first and the fixture second, or you will stub your way to a green test over a broken `_end_call`.

**Pipecat's own tests.** In the submodule, on `shuwa-main`: the minimax service tests, and
`tests/test_openai_llm_function_call_deferral.py` — the latter to confirm upstream's superseding fix
passes with our patch dropped. Plus one manual check the static reading cannot give: a deliberate
bad-key MiniMax synthesis, to confirm 1.10's `_base_resp_error` / `_trailing_base_resp_error` really
covers the "HTTP 200 with no data blocks" case `_describe_empty_response` was written for, and that the
non-200 path still shows the response body we kept.

**Alembic.** From the repository root: `alembic -c api/alembic.ini heads` must print exactly one
revision, and `alembic -c api/alembic.ini history --verbose | head -30` must show it with both parents
(neither command loads `env.py` or needs a database — F-36). The actual `alembic upgrade head` against
the test database happens inside the pytest session fixture (`api/conftest.py`), so a green step 17 is
also the upgrade proof. Run all of this **before step 20**, never after: two heads kill the api
container under `set -e` in `scripts/start_services_docker.sh:30` rather than turning a test red, so
the symptom is a dead deployment, not a failing suite. The step-13b removal must leave the head count
untouched — that is check (iv) there.

**UI.** The dependency-array resolutions are what the UI check is really testing, and a surviving
`provisionalVadPauseSecs` surfaces as TS2304. **Three gates, in the order they fire, and the first
two are the ones the plan relies on** (F-51):

1. **Step 7's identifier grep** — `provisionalVadPauseSecs` gone, both `endCallDelaySecs` and
   `userIdleMaxPrompts` declared, no conflict markers. Costs nothing and runs eight steps before
   anything is built.
2. **`make build-ui` at step 20** — `ui/next.config.ts` sets no `typescript.ignoreBuildErrors` and
   `ui/Dockerfile:48` is `RUN npm run build`, so `next build` type-checks inside the image and the
   build fails on TS2304. This is the authoritative gate, and it needs no Node on the host.
3. **Optionally, on the host:** `cd ui && npm ci`, then `npx tsc --noEmit`, then `npm run build` and
   `npm test` (= `vitest run`). Useful for a faster loop, but `.nvmrc` pins **v24.11.1** and the only
   Node here is **v25.8.0** with no v24 under nvm (§0), so a `npm ci` or `npm run build` failure that
   is specific to Node 25 is not rebase damage and is not this round's problem. `tsc --noEmit` is the
   version-tolerant one.

Also confirm upstream's new cloud-only `ui/src/components/EventBanner.tsx` does not render on our OSS
deployment.

**Images.** Step 20's `make build-api build-ui`, deliberately through the Makefile so `check-src`
runs and the `SHUWA_COMMIT` / `PIPECAT_COMMIT` build args are passed (F-25, F-33) — then the `pg_dump`,
then `docker compose --profile turn up -d api ui`, which is where the live stack actually changes.

**Deployment smoke.** After the recreate, **diff `/health` against the baseline captured at step 3b**
rather than against literals — v03's literal list said `turn_enabled: true` and the live deployment
reports `false` (F-49), so a correct build would have read as a regression:

```bash
mkdir -p agent/logs/2026-09-14/Round-0014/after
curl -s http://localhost:8000/api/v1/health \
  > agent/logs/2026-09-14/Round-0014/after/health-after.json
python3 - <<'PY'
import json
b = json.load(open("agent/logs/2026-09-14/Round-0014/baseline/health-before.json"))
a = json.load(open("agent/logs/2026-09-14/Round-0014/after/health-after.json"))
for k in sorted(set(b) | set(a)):
    if b.get(k) != a.get(k):
        print(f"{k}: {b.get(k)!r} -> {a.get(k)!r}")
PY
```

**Exactly four keys may differ**, and every one of them must: `version` `1.46.0 → 1.47.0` (upstream's,
from `api/pyproject.toml:3`), `shuwa_version` `shuwa-0.0.8 → shuwa-0.0.9`, `shuwa_commit`
`28f49a1b… →` the new HEAD (the running image is Round 0012, one behind `shuwa-current` — F-49), and
`pipecat_commit` `cb4e61b0b… →` the rebased pipecat. Any fifth difference — `status`,
`signup_enabled`, `turn_enabled`, `backend_api_endpoint`, `auth_provider`, `deployment_mode` — is a
finding. Then
`curl -s -o /dev/null -w '%{http_code}\n' https://dograh.chiachair.com/api/v1/health` → 200 and
`.../api/v1/auth/signup` → 403; log in through the UI (upstream's `7d78e304` changed how the session
cookie's Secure flag is derived, and we sit behind nginx with `X-Forwarded-Proto https`, so the login
itself is part of the test), confirm the sidebar reads `v1.47.0 (shuwa-0.0.9)` and Platform Settings
shows both commits; open a workflow's Settings and confirm the end-call delay and user-idle-prompt
fields render, save and reload. Hard-refresh the browser first — the UI caches the resolved API base URL.

**A real call.** Place one through the AICall Client at `https://shuwa.chiachair.com/call/`, so
Asterisk originates a `999`-prefixed `Local/...@from-external` channel into the Stasis app and Dograh
sees an ordinary inbound call. Check four things, in this order of importance: the farewell is **not**
truncated and the line drops about five seconds after it ends (this is the one question no amount of
reading settles — F-6 proves nothing swallows the silence, but only a call shows whether the farewell
finishes before it starts); a node transition mid-call still speaks; a deliberate silence produces the
configured number of "are you still there?" prompts and then the goodbye; and the recording lands in
MinIO and plays from `https://dograh.chiachair.com/voice-audio/…`. This is also the go/no-go gate for
FR-7 (C2). Extension 8000 maps to workflow 16 by standing user instruction, which is what this call
exercises.

**The voice-agent regression the user requires.** Every voice agent visible to the super administrator
of the deployed ACA console must still work, exercised through Dograh's authenticated text-chat API
**before** the rebase and again after, and the two transcripts compared.

*Which agents, exactly.* The deployed console is the `aca-test` stack
(`/rekt-data/pwc-deploy/shuwa/aicall-admin/deploy/aca/test`, the compose project of the running
`aca-test-db-1`). "Visible to the super administrator" means **exposed-only**: `store.Scope{All: true}`
(`aca-cli/internal/store/api_write.go:283`, `All: p.User.Role == "super_admin"`) is applied in
`ListAgents` (`api_read.go:552–579`) as `where a.organization_id = $1 and a.is_exposed and ($2::boolean or a.id = any($3::bigint[]))`
— the `All` flag relaxes the agent-id restriction and **never** `is_exposed` (F-34). The allow-list that
produces those rows is `aca.sync.agent-ids: [2, 4, 5, 11, 13, 19]` at
`deploy/aca/test/.aca-env/config.yaml:27`, and `agents.upstream_agent_id` is the Dograh workflow id
(`migrations/0001_init.sql:16–27`, populated in `internal/syncsvc/cycle.go:137–141`). Enumerate with
the query in step 3b.

As of 2026-09-19 that is six agents, on Dograh workflows **2** (大嶌屋注文受付・ボイスA), **4**
(ベリーガーデン いちご注文受付・ボイスA), **5** (ベリーガーデン いちご注文受付・ボイスB), **11**
(フルーツガーデン注文受付), **13** (大嶌屋注文受付・ボイスB) and **19** (Taxi Ride Demo (test)).
Re-run the query rather than trusting this list. Two further rows exist with `is_exposed = false`
(workflows 12 and 14); they are invisible to everyone, including the super administrator, so they are
**out of scope** — baselining them as well is a harmless superset and does not block the round if they
regress. Workflow 12 is the knowledge-base agent and the only user of `document_uuids` (F-40), which is
why D-18's removal does not touch the round's acceptance set. Workflow 16 (extension 8000) is not in
the ACA set at all and is covered by the real call above.

*The instrument.* Three calls per agent against `https://dograh.chiachair.com`:

| # | request | body |
|---|---|---|
| 1 | `POST /api/v1/workflow/{workflow_id}/text-chat/sessions` | `{"name": "R0014-baseline-<wf>"}` — response carries `workflow_run_id`, which is the `{run_id}` below |
| 2 | `POST /api/v1/workflow/{workflow_id}/text-chat/sessions/{run_id}/messages` (repeat) | `{"text": "…"}` — `text` required, `min_length=1` |
| 3 | `POST /api/v1/workflow/{workflow_id}/text-chat/sessions/{run_id}/end` | `{}` |

(`api/routes/workflow_text_chat.py` decorators at 163, 249 and 285; router prefix `/workflow`, mounted
at `api/routes/main.py:44` under `/api/v1`.) All three depend on `get_user_with_selected_organization`,
which is satisfied by the ACA stack's Dograh `X-API-Key` (F-31, D-17) — the key path is checked first
in `get_user` and "takes precedence"; `Authorization: Bearer <JWT from /api/v1/auth/login>` is the
fallback. Text chat is the right instrument because it is the one path with **no audio configuration**,
which `_end_call` explicitly skips the grace silence for — so it isolates the LLM, the node graph, the
tool calls and the disposition extraction from the teardown changes, and a difference between the two
runs is a workflow regression rather than a timing one.

*Procedure.* (1) At step 3b, before step 4, while shuwa-0.0.8 is still the running image, drive each of
the six workflows through a scripted three-to-five-turn conversation that reaches at least one node
transition and the end node, saving every response body verbatim, and write
`summarize_text_chat.py` (step 3b item 5). (2) After step 20, replay the **identical** scripts against
the rebuilt stack, saving the bodies under `…/Round-0014/after/<workflow_id>/`. (3) Run the **same,
unedited** `summarize_text_chat.py` over both sets and diff its output, per workflow:

```bash
B=agent/logs/2026-09-14/Round-0014/baseline
A=agent/logs/2026-09-14/Round-0014/after
S=agent/logs/2026-09-14/Round-0014/summarize_text_chat.py
for wf in 2 4 5 11 13 19; do            # re-derive the list, do not trust these six
  echo "--- workflow $wf"
  diff -u <(python3 "$S" "$B/$wf/final.json") <(python3 "$S" "$A/$wf/final.json") \
    && echo "identical"
done
```

The script's output is `json.dumps(..., indent=2, sort_keys=True)`, so `diff` is a real comparison and
an empty diff is an unambiguous pass. A non-empty diff is read against the nine-row table below: a
difference confined to a row marked "not compared" is not a regression; a difference in any "must" row
is. Two summaries produced by two different ad-hoc commands are not comparable, and that is how a
regression gets talked away.

*What counts as "still works" — the pass rule.* v01–v03 said "compare the structure" and named no
field, which is not something a second agent could judge. The fields exist and are stable (F-48), so
the rule is exact. For each of the six workflows, with `before` and `after` the two summary objects:

| Compared | Rule |
|---|---|
| `nodes` — ordered `payload.node_id` of every `node_transition` event across all turns | **must be equal**, same values in the same order |
| `tools` — ordered `payload.function_name` of every `tool_call_started` event | **must be equal** as an ordered list; if only the order differs, treat as a finding to investigate, not an automatic pass |
| `current_node_id` — `checkpoint.current_node_id` at the end | **must be equal** |
| `vars` — sorted keys of `checkpoint.gathered_context` | **must be equal as a key set.** Values are LLM output and are *not* compared, except where a key's value is a literal the workflow sets (an order id, a boolean flag) |
| `run_vars` — sorted keys of the run's `gathered_context` | **must be equal as a key set**; this is where `call_status`, `call_disposition` and `mapped_call_disposition` live, and those three **values** must also be equal |
| `is_completed` and `state` | **must be `true` / the same terminal state in both** |
| `faults` — `execution_error` and `session_cancelled` events | **must be empty in `after`**, and empty in `before` (a baseline with faults is not a baseline) |
| `ends` — `session_end` reasons | must be equal |
| assistant text, `tool_call_started.arguments` free-text values, timestamps, ids, `usage` | **not compared** — the LLM is not deterministic |

Any workflow that fails any "must" row **blocks the round**. Judge it on the summaries, not by reading
transcripts: the transcripts are kept so a failure can be explained, not so a pass can be argued.

The "before" run cannot be repeated later: once step 20's recreate has replaced the image there is no
cheap way back to shuwa-0.0.8 except §6, so run it first and keep the output. Note that the running image is
Round 0012 (`28f49a1b`), one commit behind `shuwa-current`; Round 0013 changed only `.gitmodules` and
`AGENTS.md`, so the baseline is still a baseline for `dfa8cd83`'s behaviour (F-49).

## 6. Rollback

A step zero, then four independent levers in increasing order of cost.

**Step zero, which v01–v03 all omitted: end any rebase that is still in progress, in *both*
repositories, before doing anything else.** This is the hole the lock check found. Several steps can
fail while a rebase is half-applied — step 4/5/6 in the superproject, step 15 in the submodule — and
in that state `git checkout shuwa-current` refuses ("you are in the middle of a rebase"),
`git reset --hard` leaves `.git/rebase-merge/` behind, and `git submodule update` walks into a
submodule that is itself mid-rebase. Nothing below works until this has run:

```bash
git rebase --abort           2>/dev/null || true   # superproject; no-op if none in progress
git -C pipecat rebase --abort 2>/dev/null || true  # submodule;    no-op if none in progress
git status --porcelain=v2 --branch | head -3       # confirm no rebase state remains
git -C pipecat status --porcelain=v2 --branch | head -3

# The state directories, tested by path. dograh-shuwa/.git is a real directory here, so the literal
# path works; pipecat/.git is a *file* pointing into .git/modules/pipecat, so ask git for the path.
test ! -e .git/rebase-merge -a ! -e .git/rebase-apply && echo "superproject clean of rebase state"
for d in rebase-merge rebase-apply; do
  test ! -e "$(git -C pipecat rev-parse --git-path $d)" || echo "pipecat STILL mid-rebase: $d"
done
```

A rebase aborted in the superproject restores `shuwa-current` to `dfa8cd83` by itself, and one
aborted in the submodule restores `shuwa-main` to `cb4e61b0b`; in the second case also
`git -C pipecat checkout shuwa-0.0.8 && git -C pipecat branch -D shuwa-main` to get back to the
state step 15 began from. Only then is the full rollback below needed at all.

**The branch archives.** `archive/pre-rebase-round-0014` in this repository (step 2) is `dfa8cd83`
with its original sixteen commits, and `archive/pre-rebase-round-0014` in the submodule is
`cb4e61b0b`. To abandon the round entirely, **after step zero above and in this order**:

```bash
git checkout shuwa-current
git reset --hard archive/pre-rebase-round-0014        # restores the old gitlink too
git submodule update --init --recursive               # moves the submodule back to cb4e61b0b
git -C pipecat checkout archive/pre-rebase-round-0014 # last: re-attach (the update leaves it detached)
```

then rebuild. The order matters: `git submodule update` re-reads the superproject's recorded SHA, so
running it *after* the reset is what puts pipecat back, and checking out a branch *after* that is what
stops it sitting detached. Note the branch named on the last line is the **archive** ref, not
`shuwa-0.0.8`: step 15 deletes the local `shuwa-0.0.8` once the archive exists at the same commit
(D-19), so the archive ref is the only name left for `cb4e61b0b`. Nothing else in the round is
destructive: the rebase creates new commits rather than rewriting the old ones in place, and both old
tips stay reachable. If the round has already been pushed, the same reset is a force-push back — which
is why the archive refs must be pushed before, not after (F-19).

**A partial rollback of C1 or of the knowledge-base removal.** Steps 13 and 13b are deliberately
single commits on top of a green checkpoint (D-5, D-18). `git revert <C1 commit>` returns the tree to
step 12: the repaired grace-period hunk, the accessor, the repaired fixtures, the rebase, all intact
and tested. Use it if the real-call smoke misbehaves and the policy object is a suspect; it removes one
variable without unwinding the rebase. `git revert <13b commit>` likewise restores the knowledge-base
code, and is safe at any time because the migration files never left the tree.

**The throwaway test containers.** `docker rm -f dograh-test-pg dograh-test-redis` (and
`dograh-test-minio` if it was created). They hold nothing anyone needs and never touched the live
stack — which is the point of step 16 not reusing it.

**The stamped alembic head.** The deployment's `alembic_version` is at `4d92a91182ff` (verified live,
F-14), in a database named `postgres`. Rolling the code back to `archive/pre-rebase-round-0014` after
`alembic upgrade head` has run against production leaves the database ahead of the code: it will be
stamped at the new merge revision, and the old code's `alembic upgrade head` will fail because that
revision does not exist in its `versions/` directory. Recovery is `alembic stamp 4d92a91182ff` — but
the schema changes upstream's three new migrations made (`c4e21b7f80a9`, `6d7b40a9c2e1`,
`3a7b91c5d402`) remain applied, and `c4e21b7f80a9` also *rewrote data*, stripping `provisional_vad` and
`provisional_vad_pause_secs` from saved workflow definitions. That data migration is not reversible
from the stamp alone. **So: take a `pg_dump` of the shuwa database immediately before the first
`alembic upgrade head` against production** — which is the api container's `CMD` at start-up, i.e. the
`docker compose … up -d api ui` that step 20 ends with. **"Immediately" is meant literally**: the dump
must sit *between* the image builds and the recreate, not before them. The live stack goes on taking
calls while the api image builds (~1.7 GB, tens of minutes), and every row written in that window is
missing from a dump taken at the start of it — which matters precisely because this is the one
artefact of the round a `git reset` cannot reproduce. Step 20 is written in that order, and the
command is its third line:

```bash
docker exec shuwa-postgres-1 pg_dump -U postgres -d postgres -Fc > /tmp/round-0014-pre-1.47.dump
```

(Keep it out of git — `agent/` is tracked, so `/tmp` or another ignored location, and delete it once
the round is signed off.) This is the one part of the round that is not undone by a git reset. Note
that the knowledge-base removal adds nothing here: it changes no schema and runs no migration.

## 7. Risks

**R-1 — The grace-period hunk (F-4). Severity: highest; already mitigated by design.** A conflict-free
merge onto a deleted attribute; the symptom is an `AttributeError` on the first graceful hang-up of
every call, i.e. a call that never ends cleanly, and nothing in CI notices until the fixtures are
repaired. Mitigation: step 8 is a numbered, blocking step, its check is `grep -n 'self\.task'`
returning nothing, and the real-call smoke exercises it.

**R-2 — The pipecat pointer regression (D-1). Severity: high; silent.** A finished rebase leaves the
gitlink at `cb4e61b0b` (confirmed by the replay oracle, F-26), reverting upstream's 1.10 bump, and the
api image installs pipecat from the working tree, so the build *succeeds* and produces an image running
a pipecat that 1.47's api code was never tested against. Mitigation: step 15's checks (c) and (d)
before any build, `check-src` in the Makefile as the second net (F-25), and
`python -c "from pipecat.services.openai.live import events"` at step 16 as the third.

**R-3 — Losing a MiniMax behaviour mid-retirement. Severity: medium; silent.** One commit carried three
changes; two-thirds is superseded and one-third is not. Dropping the wrong hunk brings back
"1004 token not match group" on the international endpoint, or silently loses the pronunciation
dictionary and the Japanese counter readings it exists to correct. `api/tests/test_minimax_japanese.py`
covers the api-side parsing, **not** the pipecat-side payload. Mitigation: step 15's check (a) — the
diff against `4e6abbc3` must show exactly three deltas — plus the bad-key synthesis in §5.

**R-4 — Two alembic heads stop the container, not the suite. Severity: medium; loud but late.**
Mitigation: step 14, step 13b's check (iv) that the removal did not move the graph, and the
`alembic heads` check run *before* step 20.

**R-5 — Teardown timing. Severity: medium; only a real call decides it.** `speech_playback.cancel_all()`
now runs at the top of `_end_call`, `retire_agents` is awaited before the terminal frame, and
`SpeechPlaybackTracker` now counts raw output audio frames. F-5 and F-6 establish that none of these
swallows or doubles the silence; what they cannot establish is whether the farewell still finishes
before the silence is queued — today that depends on the final variable extraction happening to buy the
LLM time, which is an accident of ordering, not a design. Mitigation: the real-call smoke is the gate,
and FR-7 (C2) is the principled fix if it fails.

**R-6 — Tests that fail for reasons that look like a bad merge. Severity: medium; a time sink.** Four
separate false alarms are available in this round — `self.task`, the missing `anthropic` extra,
`pipecat.services.openai.live`, and a pre-existing upstream failure this environment has never seen.
The first three are eliminated by the step ordering (8, 16, 15 respectively, all before the first
`pytest` at 17). The fourth is handled by step 17's triage rule: if the failing file is not one of our
89, reproduce it from a scratch `git worktree` at `upstream/main` before debugging.

**R-7 — Our `_call_disposed` guard is narrower than when it was written. Severity: low; latent.**
Upstream added agent transfer and the answer supervisor, both of which can queue speech and neither of
which passes through `_create_transition_func`. We do not use agent transfer, so this is latent.
Mitigation: written into the round summary (step 19).

**R-8 — The push ordering, and the dangling pins. Severity: medium; the failure appears only at clone
time.** This round re-creates sixteen SHAs and one pipecat SHA. Until the pushes happen the local tree
is right and the remote is stale — and note that step 19's commit records a pipecat SHA that is not on
any remote, so a clone of `shuwa-current` at that point would fail on the submodule even before the
force-push. Once the pushes happen, getting the order wrong strands `cb4e61b0b` (F-18) or `dfa8cd83`
(F-19). Mitigation: step 21's fixed order, archive branches pushed first, and the resolution check
after each.

**R-9 — Our Asterisk deployment doc now describes an older ARI provider. Severity: low; a wrong
document is worse than none.** `docs/shuwa/asterisk/deployment-latest.md` (307 of the 481 lines under
`docs/shuwa/`) describes the setup as of Round 0005; upstream's `7c278eeb` has since added
`providers/ari/{channel_registry,config,dial_string}.py` and
`docs/integrations/telephony/asterisk-ari.mdx`. Our simulated `_999X.` path and the extension-8000
mapping are dialplan-side and unaffected. Mitigation: FR-3 re-reads it when relocating it.

**R-10 — Scope. Severity: the meta-risk.** Twenty-eight upstream commits, 25,265 insertions and 5,312
deletions across 274 files (verified), including two feature areas (agent transfer, answer supervision)
that rewrite the engine we patch in three places. Three textual conflicts is a pleasant surprise, not
evidence that the merge is semantically safe — this round found one silent production break, one
uncompilable fixture recipe and one behaviour-changing default in code that merged perfectly.
**Budget the verification, not the rebase.**

**R-11 — The test environment is invented for this round and shares a host with production. Severity:
medium.** There is no committed recipe for running the suite on this machine; the documented one
collides with the live stack, and the obvious workaround (point `api/.env.test` at the live server)
would have the test session open an admin connection to the production database and `CREATE DATABASE`
inside it. Mitigation: step 16's two throwaway containers on 55432/56379, and the recipe written into
the round summary at step 19 so the next round does not have to rediscover it.

**R-12 (new in v03) — The knowledge-base removal leaves the database and the model disagreeing.
Severity: low; latent, and deliberate.** After step 13b the production database still carries
`ix_kb_chunks_embedding_hnsw` while `api/db/models.py` declares `ix_kb_chunks_embedding_ivfflat`, and
the query path loses `hnsw.iterative_scan = 'strict_order'`. Two ways this could bite, both remote:
a future `alembic revision --autogenerate` proposing to recreate the IVFFlat index (review, do not
accept); and a *filtered* HNSW scan returning zero rows if a knowledge base ever grows large enough for
the planner to prefer the index — at 336 chunks it sequentially scans, and the recovery is
`DROP INDEX ix_kb_chunks_embedding_hnsw;`, giving a sequential scan with full recall rather than
restoring the defective IVFFlat index. Only workflow 12 is affected at all and it is not exposed
(F-40). Mitigation: both consequences are written into the step-13b commit message and the round
summary, and `git revert` of that one commit restores the patch in full.

**R-13 (new in v04) — The rebase target is held by an unreferenced object. Severity: medium; silent
until it is fatal.** `4e6abbc3` is reachable from none of the submodule's 148 refs (F-44); it lives in
a pack, unreferenced, with the fourteen commits behind it. Default `gc.auto`/`gc.pruneExpire` apply, so
a garbage collection in the wrong window takes the whole pipecat half of the round with it — and the
symptom would be `fatal: invalid upstream '4e6abbc3'` in the middle of step 15, after eight steps of
committed work. Mitigation: step 1's `git -C pipecat fetch upstream` (moved there from step 15, and no
longer described as optional) plus its `merge-base --is-ancestor` check, and step 2's local
`pipecat-1.10-target` tag. Corollary for step 21: `4e6abbc3` is not on `origin` either, so pushing
`shuwa-main` uploads those fourteen upstream commits.

**R-14 (new in v04) — A half-finished rebase is a state the rollback did not cover. Severity: medium;
costs time, not data.** See §6, *Step zero*. Nothing is lost — both old tips stay reachable — but the
documented recovery did not run from the state the round is most likely to fail in.

**R-15 (new in v05) — A check that fails on a correct tree costs more than no check at all.
Severity: low; a time sink, and worse, a habit.** Three recursive `grep`s in §4 would have reported a
match after a perfectly correct edit, because a stale `__pycache__/*.pyc` left by step 7's own
`compileall` still carries the attribute name or string the step just removed (F-50). The damage is
not the wasted minutes: it is that an executing agent who sees a documented check fail on correct work
learns to argue with the next one. Mitigation: `--exclude-dir=__pycache__` on every recursive `grep`
in the procedure, and the reason spelled out at each of the three sites so nobody "simplifies" it away.

## 8. Follow-up rounds

**FR-1 — Regenerate the API surface (P3).** `python -m scripts.dump_docs_openapi` then
`npm run generate-client` in `ui/`, reverting our eight hand-edited lines in `ui/src/client/types.gen.ts`
first. Gated on the venv from step 16 with S1 applied, so the output matches what
`.github/workflows/pre-pr-drift-check.yml` would produce. Its own commit; note that
`docs/api-reference/openapi.json` is a single-line minified file, so it always diffs whole-file and
reviewability comes from the commit boundary, not the diff size.

**FR-2 — Delete the duplicate End Call Delay control (P4).** Remove the `endCallDelaySecs` state, the
`<Input>` block and the sync `useEffect` line from
`ui/src/app/workflow/[workflowId]/components/ConfigurationsDialog.tsx`; **keep** the
`end_call_delay_secs` and `user_idle_max_prompts` pass-throughs in its save payload, or the dialog will
blank the settings-page values. The justification is one control in one place and 27 lines out of a
file upstream is pruning — not conflict avoidance, which was false (F-24).

**FR-3 — Relocate `docs/shuwa/**` (P5) and refresh the Asterisk doc.** 481 lines currently ride into
the api image via `api/Dockerfile:170` (`COPY --chown=dograh:dograh ./docs ./docs`) while being
referenced by nothing in `docs/docs.json`. Move them to `agent/docs/`, or the Asterisk one into the
workspace repo beside `deploy/asterisk/`, and re-read it against upstream's new ARI provider (R-9).

**FR-4 — Import-order hygiene (S2).** `./scripts/format.sh` over
`api/services/pipecat/service_factory.py` and `api/services/pipecat/run_pipeline.py`, for the *next*
rebase's benefit. Skipped this round on purpose (D-11).

**FR-5 — LLM/TTS configuration cleanups.** S3: replace `_ANTHROPIC_THINKING_DISABLEABLE`, a nine-entry
hardcoded allow-list on a field with `allow_custom_input`, with a
`thinking: "auto" | "disabled" | "model_default"` configuration field mirroring how `reasoning_effort`
already treats `"auto"`. S4: delete the now-dead `run_tts` override in
`api/services/pipecat/elevenlabs_tts.py` (pipecat gates `previous_text` on
`ELEVENLABS_CONTEXT_UNSUPPORTED_MODELS = {"eleven_v3", "eleven_v3_conversational"}`, exactly the two
ids our registry offers, and has since 1.8), keep the session-ownership half, and replace the override
with a test asserting every `eleven_v3*` id in `ELEVENLABS_TTS_MODELS` is in that set — a **pipecat-bump
tripwire** that belongs on the standing rebase checklist, not just in one round.

**FR-6 — Restore and extend test coverage.** Rebuild happy-path coverage of `_create_transition_func`
on `run_engine_test_pipeline` with `MockTransport` / `MockLLMService` / `MockTTSService`, following
upstream's `api/tests/test_pipecat_engine_end_call.py`, replacing what step 11 deletes. Add D4
(`reasoning_effort` / `verbosity` plumbing: `"auto"` omits both keys, a configured value reaches
`OpenAILLMSettings.extra`, a non-gpt-5 model gets neither — the only wholly untested behaviour change
we ship, and it is on the default OpenAI path every workflow uses) and D3 (component tests for the two
call-ending form fields, following upstream's `AnswerSupervisorFields.test.tsx`).

**FR-7 — End the call on the farewell (C2).** Replace the fixed silence with a wait on the
`BotStoppedSpeakingFrame` that follows the farewell, bounded by the grace period as a ceiling.
`CallEndingPolicy` from step 13 is the seam. Highest risk of anything on this list — it changes teardown
ordering inside a method upstream rewrote for multi-agent transfer, and a missed frame means a call that
never hangs up, with only the max-duration callback as a backstop. **Gate:** starts only after this
round's real-call smoke has shown the repaired grace period behaving correctly on both the
tool-initiated and idle-timeout paths.

**FR-8 — Vary the repeated idle prompt (C4).** With `max_prompts > 1` every prompt sends an identical
instruction, so the agent can repeat itself verbatim, contradicting the docstring's "escalating
prompts". Either vary the instruction by attempt or say in the field description that it is the same
each time.

**FR-9 — Retired.** The pipecat branch-naming convention (P6) is taken in this round as D-19; there is
nothing left to follow up.

**FR-10 — Retired.** The knowledge-base HNSW fix is not offered upstream; it is removed from the fork
in this round as D-18 (step 13b). If anyone ever wants to offer it to `dograh-hq/dograh`, the patch is
`82fc5d46` and the Round 0004 plans and measurements are still under `agent/` where they were.

**FR-11 — Commit the test-environment recipe.** Step 16's venv + throwaway-container +
`api/.env.test` recipe exists nowhere in the repository, and the documented one does not work on this
host. Either add a short `agent/docs/` note or, better, a `scripts/`-adjacent fork-owned helper, so the
next rebase does not spend an hour rediscovering it. Not this round — it is documentation, and this
round is already large. Worth folding in: adding `api/.env.test` to `.dockerignore` (F-42) so the file
cannot ride into an image.

**Workspace repository (not a round here).** `deploy/shuwa/docker-compose.yaml:62` `minio/minio` →
`quay.io/minio/minio`, and the `dograh-shuwa` submodule pin, both in `/rekt-data/pwc-deploy/shuwa`
under its own `AGENTS.md`.

## 9. Revision history

### v06 — 260919-012753 (review iteration 5, the confirmation read) — **LOCKED**

A complete, fresh read of v05 as the executing agent, verifying read-only anything that was doubted,
with particular attention to v05's six fixes (are they correct, and did any of them introduce a new
error?) and to internal consistency across sections after five revisions. **Verdict: LOCKED.** No
defect of substance was found: no step that would produce wrong code, no check that could pass on a
wrong result, no ordering that leaves a repository or the live deployment in a state §6 does not
cover. No fact, resolution, decision, step order or check semantic changed in v06.

**Re-derived from the repository for v06** (not re-read — re-run)

- The **merged-tree oracle**: `git merge-tree --write-tree upstream/main shuwa-current` →
  `e23882ce8fa0d01419d4bc86ed418922203eefd5`, conflicting in exactly `pipecat` and
  `ui/src/app/workflow/[workflowId]/settings/page.tsx`. `git rev-list --count upstream/main..shuwa-current`
  = 16, `git rev-list --merges` of the same range = 0 (F-52 (i)).
- **Every count a §4 check asserts**, out of `e23882ce:api/services/workflow/pipecat_engine.py`:
  `self.task` occurs **once**, at 1384 (so step 8's "returns nothing" is provable);
  `call_worker.queue_frame` occurs **once**, at 1403 (so step 8's "is 2" is right);
  `is_call_disposed()` occurs at **1440 and 1463 only** — the definition at 1957 is
  `def is_call_disposed(self):` and genuinely does not match the pattern, so step 9's "exactly three
  lines" is right; `OutputAudioRawFrame` at **19 and 1385 only** (step 13's import removal);
  `.setter` **once**, at 292 (F-9). `_end_call_delay_secs` / `_user_idle_max_prompts` occur at
  exactly the fourteen positions step 13's check enumerates, in exactly four files.
- **F-51's two identifiers**: `const [endCallDelaySecs, setEndCallDelaySecs]` and
  `const [userIdleMaxPrompts, setUserIdleMaxPrompts]` are declared at merged **276 and 277**, so
  step 7's grep is a real check and not a tautology.
- **F-10's count**: `git grep -l pipecat_test_utils e23882ce -- api` is **16** files, all importers
  (`api/tests/conftest.py` plus fifteen `test_*.py`), none of them `pipecat_test_utils.py` itself —
  v05's correction from "twenty" to "sixteen" is right in both places.
- **F-51's gate**: `e23882ce:ui/next.config.ts` contains neither `ignoreBuildErrors` nor
  `ignoreDuringBuilds`, and `ui/Dockerfile:48` is `RUN npm run build && \`, so `next build`
  type-checks inside the image and `make build-ui` is the authoritative UI gate.
- **The `deploy/shuwa` Makefile**, read in full, because v05's headline change depends on it:
  `build-api` and `build-ui` are `docker build` and nothing else, both gated on `check-src`, both
  carrying `$(COMMITS)`; only `build` appends `docker compose --profile turn up -d api ui`. So step
  20's split — builds, then the `pg_dump`, then the recreate — is `make build` taken apart with the
  dump inserted, the live stack is untouched until the last line, and a build failure now costs
  nothing in production. `SHUWA_SHA`/`PIPECAT_SHA` use `--untracked-files=no`, so the round's ignored
  `venv/`, `api/.env.test` and `__pycache__` cannot produce a `-dirty` suffix.
- **§6's step zero, submodule half**: `git -C pipecat rev-parse --git-path rebase-merge` returns
  `/…/dograh-shuwa/.git/modules/pipecat/rebase-merge` — an **absolute** path, so the `test ! -e`
  loop is correct from any working directory. `pipecat/.git` is indeed a file
  (`gitdir: ../.git/modules/pipecat`) and `dograh-shuwa/.git` a real directory, as F-52 (iv) says.
- **§5's `/health` rule**: `HealthResponse` at `f729684e` and at `e23882ce` differ by **our three
  fields only** — upstream added no key in this window — so "exactly four keys may differ" cannot
  fire falsely on a correct build. `turn_enabled=ENABLE_COTURN` at merged 137, as F-49 says.
- **F-28/D-15**: merged `run_pipeline.py:962–967` is
  `engine.set_end_call_delay_secs(run_configs.get("end_call_delay_secs", DEFAULT_END_CALL_DELAY_SECS))`
  and the `user_idle_max_prompts` twin, the two `DEFAULT_*` names are imported at 12–13, and the
  schema values are 5.0 / 1 against the engine's 0.0 / 1 — so `CallEndingPolicy`'s split between
  dataclass defaults and `from_run_configs` reproduces today's behaviour exactly.
- **Step 13b's precondition** re-read against the replayed range, and the three KB files confirmed
  untouched by the step-12 and step-13 commits that precede it, so "exactly one commit" still holds
  when the precondition actually runs.
- **The version strings**: `api/shuwa_version.py:24` is `shuwa-0.0.8` today and
  `upstream/main:api/pyproject.toml` is `1.47.0`, so step 18's bump and §5's expected sidebar
  `v1.47.0 (shuwa-0.0.9)` agree. `AGENTS.md`'s `shuwa-0.0.8` is on line 158, as F-32 says.
- **Branch and tag names**: `archive/pre-rebase-round-0014` is free in both repositories (0001/0006/0009
  exist here, 0006/0009 in `pipecat`); `shuwa-main` is free in `pipecat` (the identically named branch
  in `dograh-shuwa`, stale at `dfd71e7b`, is a different repository and is left alone, as step 21
  says); `pipecat-1.10-target` matches no existing tag. The work branch is `shuwa-current` throughout,
  and the four commit messages are distinct and consistent between §4 and §9.

**Corrections made in v06 — all clarity, none changing what the plan produces**

1. **Step 15, stop 1, never said to stage the resolution.** Steps 5 and 6 both `git add` before
   `--continue`; step 15's code block goes straight from the message heredoc to
   `GIT_EDITOR=true git -C pipecat rebase --continue`, which git refuses while
   `src/pipecat/services/minimax/tts.py` is unmerged. The gap is older than v05 (v03 and v04 have it
   too) and it can only ever stop the round loudly, never pass on a wrong result — but an executing
   agent should not have to infer a command. Added, with the reason inline.
2. **Step 20's housekeeping offered two branches, one of them against `AGENTS.md`.** v05's new
   paragraph said the acceptance evidence could be committed "either by amending step 19's commit or
   as a one-line follow-up commit". `AGENTS.md` (*Git Workflow*) says not to amend, and amending after
   the build strands the `SHUWA_COMMIT` baked into the image, so `/health` would report a commit that
   no longer exists. The follow-up commit is now the only route, with a message, and §1's "every step
   has exactly one branch" is true again.
3. **The commit count.** §4 said the round ends with "exactly four" new commits while step 20's new
   housekeeping paragraph adds a fifth. §4 now says four plus the step-20 evidence commit, and repeats
   the no-amend rule there.
4. **§5's `/health` smoke wrote `/tmp/health-after.json`** while step 20's housekeeping expects to
   commit `health-after.json` with the round's evidence. It now writes
   `agent/logs/2026-09-14/Round-0014/after/health-after.json`, which is what the housekeeping commits
   and what the comparison reads.
5. **Step 14's `grep -rl "$REV" api/alembic/versions/`** was the one recursive `grep` in §4 without
   `--exclude-dir=__pycache__`, which made §0's blanket statement ("every recursive check in this plan
   therefore carries it") literally false. Added. The check's meaning is unchanged: a `.pyc` can only
   match an id that is genuinely taken.
6. **Step 7 now says to read the printed number, not the exit status.** `grep -c` exits 1 on a count
   of 0, so the expected-0 checks in steps 6 and 7 look like failed commands under `set -e` or in a
   `&&` chain. A one-sentence note; no command changed.

**Also checked and deliberately left alone**

`R-15` and `R-14` were listed out of order in §7 (v05 appended the new risk before the one it
renumbered around); they are now in order, with no text changed. `AGENTS.md`'s own description of
`shuwa-main` as the dograh fork's "integration branch" is stale — the branch actually developed and
deployed is `shuwa-current` — but that is a pre-existing inaccuracy in `AGENTS.md`, not in this plan,
and step 19's new text is unambiguous about which repository each `shuwa-main` belongs to. The two
OPEN items inside the procedure stay by design and neither blocks: step 16's MinIO question (narrowed
to "probably not", with the contingency command in place) and step 17's "is upstream's suite green in
this environment" (unknowable without running it; the triage rule is given in place). Nothing else in
§§0–8 was touched: the three user decisions and every step they touch, all three conflict resolutions
including the two dependency-array lines, `CallEndingPolicy`, steps 10 and 11's fixture text, step
13b, step 14, step 15's six checks, step 16's containers and ports, step 17's triage worktree, step
19's file list and both `AGENTS.md` prose blocks, step 21's push order, §6's four levers and every
risk.

### v05 — 260919-011210 (review iteration 4, the second lock check)

Read end to end as the agent who has to execute it, with every oracle and every pre-execution check
**re-run from scratch rather than re-read**. **Verdict: NOT YET LOCKED — but nothing of substance in
the plan itself moved.** No fact was found false, no conflict resolution changed, no decision
reopened, no step reordered except step 20's three commands. What changed is six defects in the
checks and in the mechanics of running them, four of them worth fixing before execution.

**Oracles and checks re-run for v05, all reproduced exactly**

- **Merged-tree oracle**: `git merge-tree --write-tree upstream/main shuwa-current` →
  `e23882ce8fa0d01419d4bc86ed418922203eefd5`, conflicting in exactly `pipecat` and
  `ui/src/app/workflow/[workflowId]/settings/page.tsx` (F-3).
- **Replay oracle**, re-implemented from scratch for the third independent time and run with this
  plan's own three resolutions applied: stops at 6/16 (gitlink, stages base `6ad4d4f3` / upstream
  `4e6abbc3` / replayed `c7f0929ba`), 13/16 and 14/16 (the settings page, one line each, block read
  out at lines 351–357); the plan's two replacement dependency-array lines confirmed
  character-for-character against upstream's list; final
  `89 files changed, 6941 insertions(+), 38 deletions(-)`; final gitlink `cb4e61b0b`;
  `grep -c provisionalVadPauseSecs` = 0 and zero conflict markers in the final file; the replayed tree
  differing from the merged-tree oracle in **only** the two conflicted paths.
- **Two new properties of the replay** (F-52): no merge commit among the sixteen, and no commit whose
  replayed tree equals its parent's — so `git rebase`'s default `--empty=drop` cannot quietly reduce
  the count and step 7's "16" is a safe literal. Checked commit by commit.
- **F-46** re-derived by walking all sixteen commits: `1f2c3f33` moves the gitlink
  `6ad4d4f3 → c7f0929ba`, `28f49a1b` moves it `c7f0929ba → cb4e61b0b`, nothing else touches it.
- **F-44 reproduced exactly**: `4e6abbc3` is an ancestor of **none** of the pipecat submodule's refs
  (every ref tested individually with `merge-base --is-ancestor`), and `refs/remotes/upstream/main`
  there is still `6ad4d4f3`. Step 1's fetch is load-bearing, as v04 says.
- **F-45 re-derived**: `git ls-tree upstream/main pipecat` → `4e6abbc3…`,
  `git ls-tree f729684e pipecat` → `6ad4d4f3…`, and the `awk '{print $3}'` in step 2 and step 15
  really does yield them.
- **The `--skip`'s two paths named from the source**: `git -C pipecat show --stat cb4e61b0b` is
  exactly `src/pipecat/services/openai/base_llm.py` and
  `tests/test_openai_llm_function_call_deferral.py`, which is precisely what step 15's check (a2)
  covers by requiring `diff --name-only 4e6abbc3..HEAD` to print one path. The conflict shape is
  reproduced both ways: `merge-tree 4e6abbc3 cb4e61b0b` conflicts in all three files, and
  `merge-tree --merge-base=6ad4d4f3 4e6abbc3 c7f0929ba` conflicts in the minimax file alone. The
  rebase order (`c7f0929ba` first) follows from `rebase --onto` replaying oldest-first — v04's
  correction stands.
- **F-16 re-read at `4e6abbc3`**: `classify_http_status_code` imported at 32, `_base_resp_error` 171,
  `_trailing_base_resp_error` 205 (called at 535 and 587), `language_boost` 115/332/484–485,
  unconditional `?GroupId=` at 399, no `pronunciation_dict` anywhere, bodyless error at 492 gaining
  only `category=` at 496, `import json` upstream's own at 13. Three deltas, as the plan says — and
  the commit message's third paragraph was read out of `c7f0929ba` verbatim to confirm what step 15
  is asking to remove.
- **Every engine line number**, re-derived from `e23882ce`: `self.task` at 1384 (the only occurrence),
  `call_worker.queue_frame` at 1403 (the only one — so "1 before, 2 after" holds), the hunk at
  1370–1386, `frame_to_push` 1364–1368, `_end_call` 1257 with 1268 → 1272 → 1273 → 1276 → 1355 →
  1361–1362, `_call_worker = task` at 145, the property 279–290 and **the file's only `.setter`** at
  292, `active_agent` 269–272, `_create_transition_func` 397 with `agent = agent or self.active_agent`
  at 407 and the guard at 419, `is_call_disposed()` called at 1440/1463 and defined at 1957 (which
  the plan's `grep 'is_call_disposed()'` correctly does not match), `_end_call_delay_secs` /
  `_user_idle_max_prompts` at exactly 247/248/250/1379/1383/1579/1913/1915/1917/1919 plus
  `run_pipeline.py:962,965` and `test_end_call_delay.py:36,37` and nowhere else under `api/`,
  `OutputAudioRawFrame` at 19 and 1385 only, `end_call_with_reason` reading `_shutdown_task` at
  1247–1255.
- **Steps 10 and 11 re-derived against the merged sources**: every `self.*` `_end_call` touches on the
  stubbed path was enumerated (`map_disposition`, `record_call_tags`,
  `perform_final_variable_extraction`, `refine_call_disposition`, `retire_agents`,
  `speech_playback.cancel_all`, `_gathered_context`, `_disposition_extraction_service`,
  `_audio_config`, `active_agent.is_child`, `__dict__.get("_agent_visits")`,
  `__dict__.get("_transfer_coordinator")`) and step 10 covers all of them and correctly omits the
  rest. `stub_agent_runtime` puts `queue_frame` on `worker`, as F-35 says.
- **F-48 re-verified against the real sources**: `WorkflowRunTextSessionResponse` at
  `workflow_text_chat.py:55–70` with `state`, `is_completed`, `gathered_context`, `session_data`,
  `checkpoint`; `_append_event` at `text_chat_runner.py:261` emitting `{type, created_at, payload}`;
  the six event types at 337/347/356/359, 621 and `text_chat_session_service.py:540`;
  `build_pending_text_chat_turn` at `…:508` giving `{id, status, created_at, user_message,
  assistant_message, events, usage}`; `default_text_chat_checkpoint` giving
  `{version, anchor_turn_id, current_node_id, messages, gathered_context, tool_state}`; and
  `_build_response` normalising both. **The extractor in step 3b is writable from the plan alone and
  reads real fields.** Route decorators re-confirmed at 163/236/249/285.
- **Alembic**: the `ast` parse over all 103 revision files of `e23882ce` → heads `3a7b91c5d402` and
  `4d92a91182ff`, and **no missing parent**, which is the other half of F-38's argument.
- **Step 13b's precondition run against the replayed tree**:
  `git log --oneline upstream/main..<replayed> -- api/constants.py api/db/knowledge_base_client.py api/db/models.py`
  prints exactly one commit, and the stat is `3 files changed, 36 insertions(+), 6 deletions(-)`.
- **Live**: `/health` reproduced field for field, including `turn_enabled: false` and
  `shuwa_commit: 28f49a1b…` (F-49), and `version` confirmed to come from `APP_VERSION` with
  `api/pyproject.toml` `1.46.0 → 1.47.0` — so the four keys §5 permits to differ are exactly the four
  that will. `alembic_version` = `4d92a91182ff`.
- **Environment**: `uv`, `redis-cli`, `ruff`, `jq` absent; `pg_isready`, `curl`, `node v25.8.0`,
  `python3.12` present; 5432/6379/9000/9001 held and 55432/56379/59000/59001 free; `.dockerignore`
  listing `api/.env` and `venv` but not `api/.env.test`; `.gitignore` `.env*` with
  `!.env.test.example`; `setup_requirements.sh:83` array with no `anthropic`; `api/Dockerfile` 40
  (anthropic first), 143, 170 and the `ARG`s at 181–182; `start_services_docker.sh:30`; the whole
  `deploy/shuwa/Makefile`.
- **The F-32 sweep run for real**: exactly `AGENTS.md:158`, `.gitmodules:4`,
  `api/shuwa_version.py:24` — and running it under plain GNU grep after a `compileall` is what
  surfaced F-50.
- **Branch and remote state**: `archive/pre-rebase-round-0014` free in both repositories;
  `shuwa-main` free in `pipecat` (it exists in `dograh-shuwa`, which is a different repository and is
  not touched); `pipecat-1.10-target` free; `upstream` push-disabled in both; one worktree only.

**Defects found in v04 and fixed**

1. **Three recursive `grep` checks fail on a correct tree (new F-50, new R-15).** Step 7 mandates
   `python3 -m compileall -q api/`; a `.pyc` carries the attribute names and string literals of its
   source; editing the `.py` does not rewrite the `.pyc`. So step 13's
   `grep -rn '_end_call_delay_secs\|_user_idle_max_prompts' api/`, step 13b's check (ii), and step
   18's check (iii) all match a stale `__pycache__` entry after a perfectly correct edit — GNU grep
   3.11 prints `binary file matches` and exits 0. Reproduced from first principles in a scratch
   directory. All three now carry `--exclude-dir=__pycache__` (step 18 also `--exclude-dir=venv`,
   since step 16 builds one in the tree), each with the reason in place so it does not get tidied
   away. §0 states the rule once. This is the same class of defect as v03's item 4, which was called
   "a check that can never pass".
2. **Step 15's reword asks a non-interactive agent to let an editor open.** "`git rebase --continue`
   here must **not** be run under `GIT_EDITOR=true`" is right about the risk (the stale third
   paragraph) and wrong about the remedy for an agent with no TTY: git then launches `vi` and the
   step hangs, or errors with no editor configured. Replaced with a deterministic recipe — write the
   replacement message to a file at stop 1, `GIT_EDITOR=true git -C pipecat rebase --continue`, and
   `git -C pipecat commit --amend -F <file>` **after stop 2's `--skip` has finished the rebase**, not
   between the stops: at stop 2 the index carries unmerged entries and `commit --amend` refuses. The
   full replacement message is given, and it is written to contain no occurrence of the string
   `base_resp` — not even inside `_base_resp_error` — because check (b) greps for exactly that, which
   is a trap a hand-written message walks straight into.
3. **Step 20 takes the production `pg_dump` before a twenty-minute build instead of immediately
   before the recreate.** §6 says "immediately before the first `alembic upgrade head`", and step 20's
   command order puts the whole of `make build` (api image ~1.7 GB, then the ui image) between the
   dump and the recreate. The live stack keeps taking calls throughout, and this dump is the one
   artefact of the round a `git reset` cannot reproduce. Step 20 is now three moves —
   `make build-api build-ui`, then the dump, then `docker compose --profile turn up -d api ui` —
   which is `make build` taken apart with the dump inserted, so `check-src` and the provenance args
   are untouched. F-33, §5 *Images* and §6 all say the same thing now. Building first also means a
   build failure costs nothing in production.
4. **The UI type-check had no place in the numbered procedure (new F-51).** §5 called
   `npx tsc --noEmit` "the required check" while §4 never ran it, and on this host `npm ci` runs
   off-`.nvmrc`. Established that the real gate is `make build-ui`: `ui/next.config.ts` sets no
   `typescript.ignoreBuildErrors` and `ui/Dockerfile:48` runs `npm run build`, so `next build`
   type-checks inside the image — but that is the *last* gate in the round, after the dump and after
   the api build. Step 7 gains a three-line identifier grep (both `endCallDelaySecs` and
   `userIdleMaxPrompts` are declared at merged lines 276–277 and used at 337–338, 353, 425–426, 826,
   844), §5's *UI* section is rewritten as three gates in firing order, and step 20 names `build-ui`
   as the proof.
5. **Step 10 still said "twenty other merged test files"** where v04's own history corrected F-10 to
   sixteen. Fixed (fifteen tests plus `api/tests/conftest.py`).
6. **§6's step zero tested for leftover rebase state in the superproject only.** Added the submodule
   half — and it cannot be a literal path, because `pipecat/.git` is a *file* pointing into
   `.git/modules/pipecat`, so the test uses `git -C pipecat rev-parse --git-path rebase-merge`.
   (`dograh-shuwa/.git` *is* a real directory here, so v04's literal path is correct for the
   superproject: only `asterisk` lives under the workspace superproject's `.git/modules`.)

**Gaps closed**

7. **§0 records that two live reads may need permission.** Step 3b's
   `docker exec aca-test-db-1 psql …` was refused to this review by the session's sandbox as a
   production read. It is not optional — §5's acceptance set is derived from it — so §0 now says to
   ask for the grant rather than fall back to the hard-coded six.
8. **The regression comparison had a pass rule but no command.** §5 now gives the per-workflow
   `diff -u <(python3 summarize_text_chat.py …before…) <(python3 … …after…)` loop, and step 3b names
   the file the extractor reads (`<workflow_id>/final.json`, the `…/end` response, which carries every
   turn because the session accumulates) so the "before" and "after" layouts match.
9. **New F-52 records four ordering questions that were tested and found harmless**, so the next
   reader does not have to re-ask them: no merge or empty commits among the sixteen; `pipecat` has no
   nested submodule at either end, so `check-src --recursive` cannot start failing because of the
   bump; upstream 1.47 introduces no hard-required environment variable and leaves
   `scripts/start_services_docker.sh` byte-identical, so the api container has no new start-up
   requirement after step 20; and `/home/rekt/deploy/shuwa` resolves to `/rekt-data/pwc-deploy/shuwa`
   with the running `shuwa-api-1` labelled
   `com.docker.compose.project.working_dir=/rekt-data/pwc-deploy/shuwa/deploy/shuwa`, so step 20's
   directory is the one that owns the live stack.

**What was checked and left alone**

The three user decisions (D-18, D-19, D-20) and every step they touch. All three conflict resolutions,
including the two dependency-array lines character for character. The `CallEndingPolicy` source, its
defaults and `from_run_configs`. Steps 10 and 11's fixture text. Step 13's blast-radius claim. Step
13b's precondition and its five checks. Step 14. Step 15's six checks, its derived SHAs and its abort
recipe. Step 16's containers, ports and `api/.env.test`. Step 17's triage worktree — confirmed sound:
`api/conftest.py` computes `.env.test` as `Path(__file__).resolve().parent / ".env.test"`, so the copy
into the worktree is read, and `git worktree add <path> upstream/main` detaches rather than colliding
with the local `main` branch that exists here. Step 19's file list and `AGENTS.md` text. Step 21's push
order. §6's four levers. Every risk R-1 … R-14.

**Lock status**

**Not locked, by a narrow margin.** Six defects were found and fixed; none of them touches a fact, a
resolution, a decision or the shape of the procedure, and four of the six are about a check
misbehaving rather than about the work being wrong. No user decision is open. The two OPEN items
inside the procedure remain by design and neither blocks: step 16's MinIO question (narrowed to
"probably not", with the command in place) and step 17's "is upstream's suite green in this
environment" (unknowable without running it; the triage rule is given in place). A confirmation read
of this file should lock it.

### v04 — 260919-005043 (review iteration 3, the lock check)

Read end to end as the agent who has to execute it tomorrow, with every pre-execution check actually
run rather than re-read. **Verdict: NOT YET LOCKED** — nine defects, three of substance, all fixed
here.

**Oracles and checks re-run for v04, all reproduced**

- The **merged-tree oracle**: `git merge-tree --write-tree upstream/main shuwa-current` →
  `e23882ce8fa0d01419d4bc86ed418922203eefd5`, conflicting in exactly `pipecat` and
  `ui/src/app/workflow/[workflowId]/settings/page.tsx` (F-3).
- The **replay oracle**, re-implemented from scratch and run with the plan's own resolutions applied:
  three stops at 6/16, 13/16, 14/16; the 13/16 conflict block read out at lines 351–357 and the plan's
  two replacement dependency-array lines confirmed character-for-character; final
  `89 files changed, 6941 insertions(+), 38 deletions(-)`; final gitlink `cb4e61b0b`;
  `grep -c provisionalVadPauseSecs` = 0. **New:** the replayed tree differs from the merged-tree oracle
  in *only* the two conflicted paths, and `api/db/models.py`, `api/constants.py` and
  `api/db/knowledge_base_client.py` are byte-identical between them.
- **Engine line numbers**, all of them: `self.task.queue_frame` at 1384, `call_worker.queue_frame` at
  1403, the hunk at 1370–1386, `frame_to_push` at 1364–1368, `_end_call` at 1257 with the ordering
  1268 → 1272 → 1273 → 1276 → 1355 → 1361; `_end_call_delay_secs` 248 and `_user_idle_max_prompts` 250;
  setters 1913–1915 / 1917–1919; `create_user_idle_handler` 1578–1580; `_create_transition_func` 397
  with `agent = agent or self.active_agent` at 407 and the guard at 419; `is_call_disposed()` at 1440
  and 1463 and defined at 1957; `should_mute_user` 1522 reading `_mute_pipeline` at 1542;
  `active_agent` 269–272 (a plain `self._active_agent` read), `call_worker` 279–290
  (`__dict__.get`), its setter 292–302 — **the only `.setter` in the file** — and
  `self._call_worker = task` at 145. `retire_agents` at 1879 with `if agent is None or not agent.is_child`
  and `is_child: bool = False` at `agent_runtime.py:85`. `cancel_all` at 129–143 clearing
  `_output_scopes`.
- **`registry.py:1239`**, `service_factory.py` 747/763/780, `run_pipeline.py` 12/13 and 962–967,
  `workflow_configurations.py` 26/30, `routes/main.py` 78–80/111/130–132.
- **Alembic**: the `ast` parse over 103 revision files in `e23882ce` → heads `3a7b91c5d402` and
  `4d92a91182ff`, no missing parents; the chain `c7a1e4f93b26 → b3d7c1a95e42 → 8295ed5886f9 → 4d92a91182ff`
  read out of the files themselves, and `f3a1c47b9e02 → c4e21b7f80a9 → 6d7b40a9c2e1 → 3a7b91c5d402`
  on the other side.
- **Live**: `alembic_version` = `4d92a91182ff`; `knowledge_base_chunks` = 336 rows carrying
  `ix_kb_chunks_embedding_hnsw`; the `document_uuids` query returning only workflow 12; the ACA query
  of step 3b returning 8 rows / 6 exposed, exactly the six workflows §5 names; the ACA `X-API-Key`
  answering `GET /api/v1/user/auth/user` with **200**, so step 3b's auth path is proven, not assumed.
- **Environment**: ports 5432/6379/9000/9001 held, 55432/56379/59000/59001 free; `uv`, `redis-cli`,
  `ruff` and `jq` absent, `pg_isready` and `pg_dump`-in-container present; `.dockerignore` lists
  `api/.env` and `venv` but not `api/.env.test`; `.gitignore` `.env*` with `!.env.test.example`;
  `setup_requirements.sh:83` / `.ps1:63` array form with no `anthropic`; `api/Dockerfile` 40/143/170
  and `ARG`s at 181–182; the `deploy/shuwa` Makefile's `build`, `check-src`, `SHUWA_SHA`/`PIPECAT_SHA`.
- **Remotes**: `origin` for both forks listed exactly as F-18/F-19 say; the superproject pins
  `dfa8cd83`.
- **Two mechanics tested rather than assumed** (new): `git update-index --cacheinfo` really does
  collapse three unmerged gitlink stages to stage 0, reproduced in a scratch repository; and git's
  gitlink out-of-sync policy means the mid-rebase submodule drift does not stop the replay
  (`submodule.recurse` unset — F-47).
- **Blast radius of step 13** (new): only three merged test files use `PipecatEngine.__new__`, and the
  third (`test_mcp_integration.py`) never calls `_end_call`.
- Sixteen of v03's own spot-checks (items 13–24 of the v03 history) re-confirmed. Nothing v03 asserted
  was found false except the items below.

**Defects found in v03 and fixed — of substance**

1. **§6's rollback did not cover a rebase left in progress.** The state the round is most likely to
   fail in — step 4/5/6 in the superproject, step 15 in the submodule — is the one state in which
   `git checkout shuwa-current`, `git reset --hard` and `git submodule update` do not do what §6 says.
   §6 gains a *Step zero*: abort both rebases, confirm no `rebase-merge`/`rebase-apply` state remains,
   and note that an abort alone often *is* the rollback. Step 15 gains its own local abort recipe. New
   R-14.
2. **The pipecat rebase target is unreachable, and the plan called the fetch optional (new F-44, new
   R-13).** `4e6abbc3` resolves but is reachable from **none** of the submodule's 148 refs;
   `refs/remotes/upstream/main` is stale at `6ad4d4f3`; the object is an unreferenced packed object and
   `gc.auto`/`gc.pruneExpire` are at their defaults. v03 wrote `git -C pipecat fetch upstream` at step
   15 with the parenthetical "4e6abbc3 already resolves locally", which invites skipping it. Moved to
   **step 1**, with a `merge-base --is-ancestor 4e6abbc3 upstream/main` check, plus a local
   `pipecat-1.10-target` tag at step 2. Confirmed that the fetch fixes it: `dograh-hq/pipecat`'s
   `refs/heads/main` is `4e6abbc3` today.
3. **The voice-agent regression's "after" comparison could not be judged.** v03 said compare "which
   nodes were visited, which tools fired, which variables were extracted, and whether the session
   reached `completed`" and named no field of the response, no pass rule, and no shared extractor —
   and `jq` is not installed here. New F-48 establishes the exact shape (`session_data.turns[*].events`
   with the six event types, `checkpoint.current_node_id` / `gathered_context` / `tool_state`,
   `state`, `is_completed`). Step 3b now writes `summarize_text_chat.py` **before** the baseline is
   taken and §5 carries a nine-row pass rule saying which fields must be equal, which are key-set-only,
   and which are not compared at all.

**Defects found in v03 and fixed — smaller**

4. **Step 15 presented the two pipecat conflicts in the wrong order** (`cb4e61b0b` first, then
   `c7f0929ba`); the rebase reaches `c7f0929ba` first, and following the text as written is a good way
   to `--skip` the patch we are keeping. Reordered, and labelled *Stop 1* / *Stop 2*.
5. **Step 15's reword would have been lost.** Steps 5 and 6 both use `GIT_EDITOR=true`; step 15 asks
   for the commit message's third paragraph to be dropped and never says the editor must open there.
   Said, with `commit --amend -F` as the non-interactive route.
6. **Step 15 had no mechanical proof that the `--skip` really reverted `base_llm.py` and the deferral
   test.** Check (b) ("one commit") does not say what that commit touches. New check (a2):
   `git -C pipecat diff --name-only 4e6abbc3..HEAD` must print exactly
   `src/pipecat/services/minimax/tts.py`.
7. **Step 13b's check (i) was self-fulfilling.** `git diff upstream/main -- <the three>` is empty
   because of the `git checkout upstream/main --` that precedes it; it cannot detect that the restore
   also discarded a later fork change. The real statement is F-39's, about the history, so it is now a
   **precondition**: `git log --oneline upstream/main..HEAD -- <the three>` must print exactly one
   commit, run before the checkout. Verified to return one in the replayed tree.
8. **Step 13's "or ruff will flag it" is wrong: nothing this round runs ruff** (D-11 skips S2, and
   ruff is not installed). Dropping the now-unused `OutputAudioRawFrame` import is made part of the
   step and part of its check.
9. **Step 17's triage worktree would have failed three ways.** `api/.env.test` is gitignored and does
   not travel to a new worktree, and `api/conftest.py` `load_dotenv`s it by path; the worktree's
   `pipecat` is unpopulated (harmless — the editable install points at the main checkout, which is
   worth saying); and the worktree is never removed. All three written out.

**Corrections of fact**

10. **D-1 said commits "15/16 and 16/16 … move the gitlink again"; only 15/16 does** (new F-46).
    `dfa8cd83` changes `.gitmodules` and `AGENTS.md` only. The conclusion is unchanged.
11. **F-10 said "twenty other merged test files" import `pipecat_test_utils`; it is sixteen** — fifteen
    tests plus `api/tests/conftest.py`.
12. **§5's deployment smoke expected `turn_enabled: true`; the live deployment reports `false`** (new
    F-49), and the running image is Round 0012 (`28f49a1b`), one commit behind `shuwa-current`. A
    correct build would have read as a regression. Replaced with a diff against a `/health` baseline
    captured at step 3b, with exactly four keys permitted to change.

**Gaps closed**

13. **New §0, *Prerequisites*.** v03 mentioned network once, for `uv`. §0 lists what is installed,
    what is not (`uv`, `redis-cli`, `ruff`, `jq`), the Python 3.12-vs-3.13 and Node 25-vs-`.nvmrc`
    mismatches with their triage consequences, and a per-step table of which host each step needs.
14. **Step 16's MinIO OPEN narrowed to "probably not".** No file under `api/tests/` references
    `minio`, `boto3`, `s3_client`, `aioboto3` or `Minio(`; the only object-storage modules are
    `api/services/filesystem/{minio,s3}.py` and no test imports them. The container command stays, as
    a contingency, with `test_md_document_upload.py` named as the one to watch.
15. **§5's UI check re-pointed at `npx tsc --noEmit`** as the required gate, since that is what proves
    the dependency-array resolutions, and `npm ci`/`npm run build` run off-`.nvmrc` here.
16. **Step 18's check (ii) needs the venv activated**, and `test_shuwa_version.py` is a pure unit test
    (it imports `HealthResponse` and reloads the module under `monkeypatch`) — said, so nobody goes
    looking for a server.
17. **Step 19's file list now says to enumerate untracked `agent/` paths** rather than copying a list
    that a later review iteration will invalidate, and names step 3b's new artefacts
    (`baseline/`, `health-before.json`, `summarize_text_chat.py`).
18. **Step 15's two SHAs are now derived** from `git ls-tree upstream/main pipecat` and
    `git ls-tree f729684e pipecat` (new F-45) instead of quoted, so the round stays correct if
    `dograh-hq/pipecat` moves `main`.
19. **Step 1 gained two states to confirm**: `submodule.recurse` unset (F-47 depends on it) and the
    pipecat reachability check; and it now cites the verification that none of the sixteen replayed
    commits creates any of the untracked `agent/` paths.

**What was checked and left alone**

The three user decisions (D-18, D-19, D-20) and every step they touch. The conflict resolutions. The
`CallEndingPolicy` source, its defaults and `from_run_configs`. Steps 10 and 11's fixture text —
re-derived the complete set of attributes `end_call_with_reason` and `_end_call` touch and confirmed
step 10 stubs all of them and correctly omits `_get_otel_context` / `_organization_id` /
`_workflow_run_id` / `_agent_visits` / `_transfer_coordinator`. Step 14. Step 16's containers, ports
and `api/.env.test`. Step 20's `pg_dump`-then-`mv`-then-`make build` order. Step 21's push order.
D-19's one cosmetic wrinkle is noted and not changed: `AGENTS.md` calls `shuwa-main` "the integration
branch" of the dograh fork, but the branch actually developed and deployed is `shuwa-current` and
`origin/shuwa-main` is stale at `dfd71e7b` — step 19's `AGENTS.md` text should therefore be explicit
about which repository each `shuwa-main` belongs to.

**Lock status**

**Not yet locked.** Everything above is fixed in this file and no user decision is open, so the only
thing standing between v04 and a lock is one more read of *this* text by an agent who has not written
it. The two OPEN items inside the procedure remain by design and neither blocks: step 16's MinIO
question (now narrowed to "probably not", with the command in place) and step 17's "is upstream's
suite green in this environment" (unknowable without running it; the triage rule is given in place).

### v03 — 260919-001257 (review iteration 2, and the three user decisions)

Reviewed as the agent who has to execute it. The replay oracle (F-26) was **re-run independently** and
reproduced v02's result exactly — three stops at 6/16, 13/16, 14/16; final stat
`89 files changed, 6941 insertions(+), 38 deletions(-)`; final gitlink `cb4e61b0b`; seven key blobs
byte-identical to the merged-tree oracle. All sixteen of iteration 1's fixes were spot-checked against
the repository and **fifteen are correct as written**; the sixteenth (the version-bump sweep) is
correct in intent and broken in execution. What changed:

**User decisions applied — nothing is OPEN any more**

1. **U-3 → D-18: the knowledge-base patch is removed this round.** New step 13b, its own commit, placed
   after C1 and before the alembic step so the first `pytest` sees the final tree. Removal is
   `git checkout upstream/main -- api/constants.py api/db/knowledge_base_client.py api/db/models.py` plus
   `git rm api/tests/test_knowledge_base_vector_index.py`, which is provably exact because the patch is
   the only fork delta in those three files (new F-39). The three alembic revision files **stay**: new
   F-38 establishes that `8295ed5886f9` names `b3d7c1a95e42` as a parent, `4d92a91182ff` descends from
   it, and the production database is stamped at `4d92a91182ff` — so deleting the revision file would
   break `alembic upgrade head` at api container start-up under `set -e`. Adding a new migration to
   restore IVFFlat was considered and rejected (it creates another fork-owned revision, and it would
   deliberately restore an index measured at 50.7% recall). Alembic consequences: none — the head count
   and the new merge revision's parents `("4d92a91182ff", "3a7b91c5d402")` are unchanged, and step 13b's
   check (iv) proves it. New F-40 verifies the premise live: only workflow 12 has a non-empty
   `document_uuids` and it is not exposed. New R-12 records the residual model/database disagreement and
   its one-line recovery. FR-10 retired; §5's named-test list drops to seven files.
2. **U-1 → D-19: the per-version pipecat branch rename is retired; the stable name is `shuwa-main`.**
   Chosen over a bare `shuwa` so one convention covers both forks (`deepera/dograh` already calls its
   integration branch `shuwa-main`). Step 15 now creates `shuwa-main`, deletes the local `shuwa-0.0.8`
   *after* confirming `archive/pre-rebase-round-0014` is at `cb4e61b0b`, and gained a fifth check for
   the branch list and the `.gitmodules` diff. Step 19 carries the exact `AGENTS.md` replacement text.
   §6's rollback now names the archive ref instead of the deleted `shuwa-0.0.8`. FR-9 retired.
3. **U-2 → D-20: `stability` stays at 1.0 and the divergence is documented in `AGENTS.md` too.** Step 18
   keeps `default=1.0` and adds the field-description sentence; step 19 adds a new `AGENTS.md` section,
   *Deliberate divergences from upstream defaults*, with the exact table text — the point being that the
   next rebase must re-decide it rather than silently inherit upstream's next move.

**Defects found in v02 and fixed**

4. **Step 18's version sweep could never pass (new F-37).** v02 replaced v01's include-filtered grep
   with `… | grep -v '^\./agent/'`. On this host `grep -r … .` prints paths **without** the `./` prefix,
   so the filter matches nothing and the check returns 50 lines forever — including after every edit is
   made. Verified by running it. Replaced with `--exclude-dir=agent`, which grep applies itself.
5. **Step 9's check describes output the command cannot produce.** `grep -n 'is_call_disposed()'` does
   not match the definition line `def is_call_disposed(self):`, so the result is three lines, not
   "three call sites plus the definition at 1957". Corrected, with the reason stated so nobody hunts a
   missing fourth line.
6. **Step 19's commit omitted the plans and the reviews (new F-41).** `AGENTS.md` calls both durable
   project records and `82fc5d46` (Round 0004) is the precedent — it committed
   `agent/plans/2026-08-10/Round-0004/*` and `agent/reviews/2026-08-10/Round-0004/*` with the code.
   v02's step-19 file list left this round's `agent/plans/2026-09-18/`, `agent/plans/2026-09-19/` and
   `agent/reviews/2026-09-18/` out, so its own "`git status --porcelain` is clean apart from…" check
   could not pass. Added to both.
7. **F-6 cited a blank line.** `should_mute_user` is at merged `pipecat_engine.py:1522` and reads
   `_mute_pipeline` at 1542; 1508 is blank. Substance unaffected; the number is fixed.
8. **Step 16's Redis readiness check is unrunnable here (new F-43).** `redis-cli` is not installed on
   this host (`pg_isready` is). Replaced with `docker exec dograh-test-redis redis-cli -a redissecret ping`.
9. **Step 11 changed the fixture's return type without changing its call site.** `_engine` now returns
   `(engine, recorder)`, so `engine = _engine(disposed=True)` and
   `engine.task.queue_frame.assert_not_awaited()` both had to change; v02 implied the second and never
   mentioned the first. Both are now written out, along with the note that `SimpleNamespace` and
   `AsyncMock` imports both stay.
10. **Step 13 never said to add the new imports.** `pipecat_engine.py` and `run_pipeline.py` each need
    `from api.services.workflow.call_ending import CallEndingPolicy`; a step that otherwise gives full
    source should not leave that implicit. Also corrected "the comment at 247" to "their comments at
    246–247 and 249", and the setter line ranges to 1913–1915 / 1917–1919.
11. **`api/.env.test` would have shipped inside the api image (new F-42).** `.dockerignore` lists
    `api/.env` but not `api/.env.test`, and `api/Dockerfile:143` copies `./api` wholesale. Step 20 now
    moves it aside before `make build`, and FR-11 suggests the permanent fix. (`venv/` is safe — it is
    in both ignore files, so it neither dirties `check-src` nor enters the build context.)
12. **Step 17's env-sourcing was presented as a requirement.** `api/conftest.py:24–25` `load_dotenv`s
    `api/.env.test` itself, so `set -a && source api/.env.test` is belt-and-braces. Said so, and
    simplified the command.

**Verified unchanged from v02 (spot-checks, all passing)**

13. The `CallEndingPolicy` defaults and `from_run_configs` (F-28, D-15): merged `pipecat_engine.py:248`
    is `0.0` and `:250` is `1`; `run_pipeline.py:962–967` supplies the schema defaults; the setters
    clamp `max(0.0, float(x or 0.0))` (1915) and `max(1, int(x or 1))` (1919); `text_chat_runner.py`
    never calls either. The `call_ending.py` source compiles against real imports —
    `OutputAudioRawFrame` lives in `pipecat.frames.frames` and both `DEFAULT_*` constants exist at
    `api/schemas/workflow_configurations.py:26,30`.
14. The `_end_call` replacement (F-4, F-7): `self.task.queue_frame` at 1384, `self.call_worker.queue_frame`
    at 1403, the block at 1370–1386, the ordering 1268 → 1273 → 1276 → 1355 → 1361 → 1364 → hunk → 1403.
    `grep -c 'call_worker\.queue_frame'` really is 1 before and 2 after.
15. The settings-page lines: both were re-read out of an independent replay, and the final tree's
    `grep -c provisionalVadPauseSecs` is 0.
16. The alembic merge command and working directory (F-36): `script_location = %(here)s/alembic` (line
    6) is cwd-independent, `prepend_sys_path = .` (line 16) is not, and both `scripts/makemigrate.sh:33`
    and `scripts/migrate.sh:24` run from the repository root. The `ast` head parse reproduces
    `3a7b91c5d402` and `4d92a91182ff` over 103 revisions.
17. The pipecat commands: `-C pipecat` is present on `merge-base` as well as `rev-parse` (v02 fix 4);
    the index-based pointer check `git ls-files -s pipecat` is the right one (v02 fix 5); the three
    MiniMax deltas are confirmed absent at `4e6abbc3` (import at 32, helpers at 171/205,
    `language_boost` at 115/332/484, unconditional GroupId at 399, no `pronunciation_dict`, bodyless
    error at 492); `import json` is upstream's own at line 13, so deleting `_describe_empty_response`
    strands nothing.
18. The version-bump grep's *target list* (F-32): exactly `api/shuwa_version.py:24`, `.gitmodules:4`,
    `AGENTS.md:158` — only the filter was wrong.
19. The test-database plan (F-30, D-16): no `venv/`, no `api/.env`, no `api/.env.test`; `python3` is
    3.12.3 and `python3.12 -m venv` works; `uv` absent; live stack holds 5432/6379/9000/9001 and
    55432/56379/59000 are free; `api/conftest.py:113–154` creates `test_db` and runs
    `alembic upgrade head`; sixteen merged test files use those fixtures; `--dev` skips the submodule
    update (lines 57–60).
20. The regression harness (F-31, D-17): `get_user` checks `X-API-Key` first; the route decorators are
    at 163/236/249/285 with prefix `/workflow` under `/api/v1`; the bodies are
    `{name?, initial_context?, annotations?}`, `{"text": …}` with `Field(min_length=1)`, and `{}`; the
    response carries `workflow_run_id`. Added a concrete authenticated GET for the key smoke test,
    `GET /api/v1/user/auth/user`, in place of v02's "any authenticated GET will do".
21. The rollback order (v02 fix 8): reset → `submodule update` → checkout is right, and only the branch
    named on the last line changed (see item 2).
22. The `pg_dump` placement (v02 fix 16): correct — the api container's `CMD` runs
    `alembic upgrade head` — and now written as the literal first line of step 20 so it cannot be
    skipped, with the dump path moved out of the tracked `agent/` tree.
23. Which steps commit (v02 fix 14): still right, updated to four new commits because of step 13b.
24. `make build` (F-33), `check-src` (F-25), the ARGs at `api/Dockerfile:181–182`, and the
    `anthropic`-less extras arrays at `setup_requirements.sh:83` / `.ps1:63` — all re-read and correct.

**Lock status**

**Lockable.** No user decision is open. Two OPEN items remain inside the procedure, both by design and
neither blocking: step 16's "does the suite need a live MinIO" (the command to add one is given in
place, and it is a five-minute answer once the suite runs), and step 17's "is upstream's suite green in
this environment" (unknowable without running it; the triage rule is given in place). Both are
questions the execution answers on its first pass, not design questions someone has to decide first.

### v02 — 260918-235127 (review iteration 1)

Reviewed as the agent who has to execute it; every fact re-checked in the repository, the live
containers and the live ACA database. v01's facts F-1 … F-25 all held up on re-verification except the
line numbers noted below. What changed:

**Correctness defects fixed**

1. **`CallEndingPolicy` defaults would have changed behaviour (step 13, new F-28, D-15).** v01
   specified `grace_secs: float = DEFAULT_END_CALL_DELAY_SECS` (5.0) and told step 13 to replace the
   constructor fields with `CallEndingPolicy()`, but the engine's current unset default is
   `self._end_call_delay_secs: float = 0.0` (merged line 248), and `text_chat_runner.py:658,960`
   construct an engine and never call the setter. The commit claims to be behaviour-preserving; it
   would not have been. v02 pins the dataclass defaults to `0.0` / `1`.
2. **`from_run_configs` was under-specified and would have zeroed the grace period for every
   workflow (step 13).** v01 said only "applies the clamping the engine setters do today". The clamping
   is `max(0.0, float(x or 0.0))`, so an absent key yields 0.0 — but the real behaviour comes from
   `run_pipeline.py:963`'s `run_configs.get("end_call_delay_secs", DEFAULT_END_CALL_DELAY_SECS)`. v02
   gives the full source of `call_ending.py`.
3. **Step 13's check listed a file the step does not touch (new F-29).**
   `api/tests/test_user_idle_prompts.py` constructs `UserIdleHandler` directly and never goes through
   the engine, and C1 does not change that class's signature. v02 removes it from the commit and from
   the check, and says so explicitly.
4. **Step 15's ancestry guard could not run (step 15 check c).** v01 wrote
   `git merge-base --is-ancestor 4e6abbc3 $(git -C pipecat rev-parse HEAD)` — `merge-base` without
   `-C pipecat`, so it executes in the superproject where `4e6abbc3` is not an object. Fixed.
5. **Step 15's pointer check looked at the wrong place (step 15 check d).** v01 required
   `git ls-tree HEAD pipecat` to have changed, but at that point the new gitlink is only `git add`-ed,
   not committed, so `HEAD` still shows `cb4e61b0b` and the check fails on a correct execution. v02
   checks the index (`git ls-files -s pipecat`, `git diff --cached --submodule=short pipecat`).
6. **`AGENTS.md` was never scheduled for editing under U-1 Option A, and step 18's grep could not see
   it (new F-32).** `AGENTS.md:158` names `shuwa-0.0.8`; v01's version sweep filtered on
   `*.py`/`*.ts`/`*.tsx`, which matches neither `AGENTS.md` nor `.gitmodules`, and its parenthetical
   about `.gitmodules` therefore could never fire. v02 makes the `AGENTS.md` hunk mandatory in **both**
   branches of U-1 and replaces the check with a whole-tree sweep that enumerates the three expected
   pre-edit hits.
7. **Wrong line numbers (new F-27).** `registry.py` `stability` is 1165 *before* the rebase and **1239**
   after; `service_factory.py`'s `stability` is 649/665/682 before and **747/763/780** after. v01's
   F-22 and step 18 quoted the pre-rebase numbers for a file the executing agent edits post-rebase.
8. **The rollback commands were in an order that undoes itself (§6).** v01 had
   `git -C pipecat checkout shuwa-0.0.8` *before* `git submodule update --init --recursive`, which then
   re-reads the superproject SHA and detaches it again. Reordered, with the reason stated.

**Executability gaps closed**

9. **No venv was created before `./scripts/setup_requirements.sh --dev` (step 16, new F-30).** The
   script installs into the active interpreter; there is no `venv/` here and `uv` is not installed
   either. v02 adds `python3.12 -m venv venv && source venv/bin/activate` and notes the network
   requirement.
10. **The test database could not be obtained the documented way (step 16, new F-30, D-16, R-11).**
    `api/.env.test.example` and `docker-compose-local.yaml` want 5432/6379/9000/9001, all held by the
    live shuwa stack; and pointing `api/.env.test` at the live server would make `api/conftest.py` open
    an admin connection to the production database (which is named `postgres`, not `dograh`). v02
    specifies two throwaway containers on 55432/56379 and the exact `api/.env.test`, and records that
    the pytest session fixture creates `test_db` and runs the alembic upgrade itself — so a green step
    17 *is* the merge-revision proof, and §5's separate "`alembic upgrade head` against the test
    database" was redundant.
11. **The regression baseline's auth claim was wrong (new F-31, D-17).** v01 said the ACA `X-API-Key`
    could not be used. `api/services/auth/depends.py:33–41` checks `X-API-Key` first and it "takes
    precedence"; the GET-only restriction belongs to ACA's Go client, not to the API. v02 uses the key,
    with the JWT login as fallback, and adds the three request bodies and the `workflow_run_id`
    response field, none of which v01 gave.
12. **Step 14 offered a command that needs a step that comes later.** v01 suggested `alembic merge`
    "once the venv exists (step 16)" from inside step 14. v02 gives a complete hand-written route
    (including generating and collision-checking the revision id) and says that if you prefer the
    generated route you must move the whole step after 16; it also records that `merge`/`heads`/
    `history` need no database but must run from the repository root (new F-36).
13. **Only the final dependency-array line was given (step 6).** The intermediate line, after 13/16 and
    before 14/16, is now given too; both were read out of the replay oracle.
14. **Which steps commit was never stated.** v02 adds a short paragraph at the top of §4: 12 and 13 are
    their own commits, 14/15/16/18 are swept into one commit at 19, and step 19's check now enumerates
    that commit's expected file set.
15. **Step 20's build command.** `make build` is a single target that builds both images *and* recreates
    api+ui (new F-33); v01's `make build-api && make build-ui` plus a later `make up` is two extra
    commands for the same result.
16. **`pg_dump` had no command and no placement.** §6 now gives the exact command and says it must run
    before step 20, because the api container's `CMD` runs `alembic upgrade head` at start-up.

**Strengthened**

17. **New replay oracle (F-26).** The rebase was simulated commit-by-commit, read-only, with
    `git merge-tree --merge-base=` + `git commit-tree` against a scratch index. It confirms exactly
    three stops (6/16, 13/16, 14/16), both conflict blocks verbatim, the final gitlink `cb4e61b0b`, and
    an exact `89 files changed, 6941 insertions(+), 38 deletions(-)` — v01 said "roughly 6,941". Seven
    key files in the replayed result are byte-identical to the merge-tree oracle, so the oracle's line
    numbers are safe to quote.
18. **Step 10's fixture is now the full replacement text**, with the reason for every line and explicit
    notes on why `engine._call_worker` (not `engine.call_worker`, whose setter also writes
    `_active_agent.worker`) and why `_transfer_coordinator` / `_agent_visits` need no stub. Step 11 is
    likewise full text, and records that `stub_agent_runtime(queue_frame=X)` puts `X` on
    `worker.queue_frame` (new F-35), so the test must keep its own reference.
19. **Step 8 now gives the replacement comment**, not just "extend the comment", and adds a third check
    (`grep -n 'on the task'`).
20. **Step 4 warns not to run `git submodule update` mid-rebase**, and step 1 states that the untracked
    `agent/` paths will not block the replay.
21. **Step 17 gained an OPEN triage rule** for a failure in a file that is not one of our 89: reproduce
    it from a scratch worktree at `upstream/main` before assuming the rebase caused it. Nobody has run
    upstream's suite in this environment, so "green" is an assumption, and R-6 now lists it as the
    fourth false alarm.
22. **F-34 answers the question the reviewer was asked to settle:** "seen by the super admin" is
    **exposed-only** — `ListAgents` applies `a.is_exposed` unconditionally and `Scope.All` relaxes only
    the id filter. The six-workflow list was confirmed against the live `aca-test` database (8 rows, 6
    exposed). Baselining all eight is a harmless superset.
23. **U-1's argument was rebalanced.** v01's case for Option A rested partly on avoiding an `AGENTS.md`
    amendment; since F-32 shows `AGENTS.md` is edited either way, that argument is weaker than stated.
    The recommendation (Option B) is unchanged. U-1, U-2 and U-3 remain **OPEN** and are labelled so.
24. **New R-11** (the invented test environment) and **new FR-11** (commit the recipe).

### v01 — 260918-233120

Merged the rebase plan (`…-230720`) and the refactor plan (`…-230800`) after the two cross-reviews in
`agent/reviews/2026-09-18/`, establishing F-1 … F-25 and D-1 … D-14, the twenty-two step procedure and
the U-1/U-2/U-3 decisions.
