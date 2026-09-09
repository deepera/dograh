# Round 0009: Rebase onto upstream 1.46, and pipecat 1.8

## User Prompts

### Rebase onto upstream

I would like to start a new round in dograh-shuwa which will rebase the branch shuwa-current onto the upstream branch main. If necessary, rebase the pipecat submodule as well.

Assistant: Done in both repositories. Upstream moved 22 commits (`689ca048` → `f729684e`, version 1.45.0 → 1.46.0) and its tip is a **pipecat 1.8 bump**, so the submodule had to move too — 1018 commits, `ca89ca3c2` → `6ad4d4f33`.

**The pipecat patch is still needed**, checked before rebasing it as `AGENTS.md` asks: 1.8 still has no `pronunciation_dict`, no `base_resp` error surfacing, and still appends `?GroupId=` unconditionally — the behaviour that breaks MiniMax's international endpoint for us. One conflict, purely upstream's `_NotGiven` → `NotGiven` sentinel rename; diffing our patch old against new shows exactly one changed line.

**Three conflicts in the fork**: the Dockerfile extras (upstream added `aws-nova-sonic`, we had added `anthropic` — both kept), the submodule pointer (expected), and nothing else. The other four overlapping files auto-merged with our features intact.

**The alembic trap returned.** Upstream's new `f3a1c47b9e02` hangs off `d4b83a1f6c27`, the same parent as our Round 0006 merge revision, giving two heads and a container that will not start. Fixed with a second merge revision, not a re-parent, for the same reason as last time: the live database is stamped at `8295ed5886f9`, so re-parenting would leave alembic believing it was already at head and upstream's data migration would silently never run. `--sql` could not verify it this time — upstream's is an online-only data migration — so it was proved against a throwaway database built to the live stamp.

**Notable:** pipecat 1.8 **fixed the bug Round 0007 found** — `eleven_v3_conversational` is now in `ELEVENLABS_CONTEXT_UNSUPPORTED_MODELS`. Our override is no longer load-bearing for that id, but upstream's set is still an exact match while our routing rule is an `eleven_v3` prefix, so a future `eleven_v3_*` would arrive unprotected. Kept as a guard, docstring corrected, and an A/B over six live runs confirmed it is harmless.

2235 tests pass against a 2040 baseline, no regressions.

### Deploy

Deploy to the production. Make sure the version number is correctly handled.

Assistant: `SHUWA_VERSION` bumped to **shuwa-0.0.5** — this round changes what is deployed, which is exactly when `AGENTS.md` says to bump it. The main version comes from upstream and moved itself to 1.46.0.

Committed before building, so the image records a real commit rather than a `-dirty` one — the ordering mistake Round 0008 made and noted.
