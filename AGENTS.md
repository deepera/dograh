# Dograh - Project Overview

Dograh is a voice AI platform for building and deploying conversational AI agents with telephony and WebRTC support.

## Project Structure

```
dograh/
├── api/              # Backend - FastAPI application
├── ui/               # Frontend - Next.js application
├── scripts/          # Helper scripts for local development
├── docs/             # Mintlify documentation
├── pipecat/          # Pipecat framework (git submodule)
├── docker-compose.yaml       # Production/OSS deployment
├── docker-compose-local.yaml # Local development services
```

## Tech Stack

- **Backend**: Python with FastAPI
- **Frontend**: Next.js 15 with React 19, TypeScript, Tailwind CSS
- **Database**: PostgreSQL with SQLAlchemy (async)
- **Cache/Queue**: Redis with ARQ for background tasks
- **Storage**: MinIO (S3-compatible) for audio files

## Local Development

Contributor setup and service startup are documented in `docs/contribution/setup.mdx`.

## Environment Configuration

- `api/.env` - Backend environment variables. Source this when running repo-owned backend scripts against the dev DB (e.g. `python -m scripts.dump_docs_openapi`).
- `api/.env.test` - Test-only environment variables. Source this when running pytest so tests hit the test DB and never the dev/prod credentials in `api/.env`.
- `ui/.env` - Frontend environment variables

Typical invocation:

```bash
# Tests
source venv/bin/activate && set -a && source api/.env.test && set +a && python -m pytest api/tests/...

# Backend scripts
source venv/bin/activate && set -a && source api/.env && set +a && python -m scripts.dump_docs_openapi
```

---

# The fork's version

`api/shuwa_version.py` holds `SHUWA_VERSION` — `shuwa-<major>.<minor>.<patch>`, the
fork's own version, separate from upstream's in `api/pyproject.toml`. Upstream's
number moves whenever we rebase (1.44.0 became 1.45.0 in Round 0006 without us
releasing anything); ours identifies what this deployment is running.

**Bump it in the round that changes what gets deployed**, and only there. It is the
single source of truth: the UI keeps no copy, reading it from `/health` — shown as
`v1.45.0 (shuwa-0.0.4)` in the sidebar, and in full on the Platform Settings page
alongside the commits of `dograh-shuwa` and `pipecat`.

Those commits are **build arguments**, not something the running image can discover:
`.dockerignore` excludes `.git`, so an image has no repository to ask. They are
declared as `ARG`s in `api/Dockerfile` and passed by `deploy/shuwa/Makefile`. A
value of `unknown` means the image was built by a bare `docker build` rather than
`make build-api`; a `-dirty` suffix means the working tree had uncommitted changes,
so the commit alone does not describe the image.

# Deliberate divergences from upstream defaults

Settings where the fork ships a different default from upstream's. Each one changes behaviour for
every workflow that never touched the field, so a rebase must re-decide it rather than silently
take upstream's value back.

| Setting | Upstream | Ours | Since | Why |
|---|---|---|---|---|
| ElevenLabs `stability` — `api/services/configuration/registry.py`, applied in `api/services/pipecat/service_factory.py` | `0.8`, hardcoded on the WebSocket path | a configurable field, `default=1.0` | Round 0007 | Eleven v3 honours three discrete values, and the deployed agents were tuned by ear at 1.0. Re-confirmed in Round 0014: going back to 0.8 would change the voice of every agent tuned since Round 0007, so non-v3 models run steadier here than on an upstream deployment. |

# Agent Log Mechanism

This fork tracks its own bug-fixing and feature-enhancement work using a
round-based agent log, kept under `agent/`. This is local to our branches and is
layered on top of the upstream Dograh project; it does not change how upstream
code is organized.

## Agent Records Layout

```text
agent/           # Development round records for this fork's own work
  logs/          # Round logs grouped by date
    YYYY-MM-DD/  # Log directories for a specific date
      Round-NNNN/# Files for a specific development round
  plans/         # Design and implementation plans grouped by date
    YYYY-MM-DD/  # Plan files for a specific date
  reviews/       # Review reports grouped by date
    YYYY-MM-DD/  # Review report files for a specific date
```

## Round Workflow

Development is organized by rounds instead of issues.

- Round numbers use four digits, for example `0001`.
- Round directories are named `Round-NNNN`.
- Round logs live under `agent/logs/YYYY-MM-DD/`.
- A round directory path looks like `agent/logs/YYYY-MM-DD/Round-NNNN/`.
- For historical rounds, the date directory is the earliest git commit date touching that round directory.
- For a newly created next round directory that does not have git history yet, place it under the current UTC date.

Each round directory may contain:

- `session.md`: prompt log and assistant conversation summary for the round
- `summary.md`: work summary and notes for future reference
- Other files relevant to that round

Historical migrated rounds may contain only `summary.md` when no session log exists.

Plans are stored under `agent/plans/YYYY-MM-DD/`. Keep the filename convention `YYMMDD-HHMMSS-<topic>.md` inside each date directory.

Review reports are stored under `agent/reviews/YYYY-MM-DD/`. Keep the filename convention `YYMMDD-HHMMSS-<topic>.md` inside each date directory.

## Plan Conventions

- Use `agent/plans/YYYY-MM-DD/` for implementation plans.
- Keep the filename convention: `YYMMDD-HHMMSS-<topic>.md`.
- When backfilling or renaming older files that do not have a known time, use `000000` for the time portion.
- Plans should describe concrete implementation steps, affected files, and verification commands.
- Update an existing plan when the design changes during review instead of creating ad hoc duplicate plan files unless explicitly asked.
- Treat plans as durable project records, not transient scratch notes.

## Review Conventions

- Use `agent/reviews/YYYY-MM-DD/` for review reports.
- Keep the filename convention: `YYMMDD-HHMMSS-<topic>.md`.
- When backfilling or renaming older files that do not have a known time, use `000000` for the time portion.
- Do not create or modify files under `agent/reviews/` unless explicitly asked.
- When asked to review or simplify code, default to producing a review report first and do not modify code unless explicitly asked.
- The common plan review loop is:
  1. Write the review report without modifying the plan.
  2. Update the plan in response to the report.
  3. Append a response summary to the review report.
  4. If another reviewer follows up, append verification notes to the same report until the plan is locked down.
- Keep review reports focused on strengths, issues with severity, and design considerations.

## Commit Workflow

When asked to commit a round without additional instructions:

1. Update the current round directory.
2. Append the assistant summary for that round to `session.md`.
3. Update `summary.md` and any other relevant round files.
4. Commit locally with a concise message that is shorter than `summary.md`:
   - First line: `[Round NNNN] <short summary>`
   - Optional additional lines: concise supporting details
   - Total commit message length: typically 1 to 10 lines
5. Create the next round directory at `agent/logs/YYYY-MM-DD/Round-NNNN/` using the current UTC date and add an empty `session.md`.

## Git Workflow

- **Fork remote**: `origin` → `git@github.com:deepera/dograh.git` — our fork. Push our own branches here.
- **Upstream remote**: `upstream` → `https://github.com/dograh-hq/dograh.git` — the upstream OSS project (add it when syncing is needed). Treat upstream as read-only; never push to it.
- Maintain our own branches for bug fixing and feature enhancement (e.g. `shuwa-main` as the integration branch, with topic branches off it).
- Commit rounds to the currently checked-out branch. Do not create a branch per round.
- Do not push unless explicitly asked; when pushing, push to `origin` (the fork), never to `upstream`.
- Do not amend commits unless explicitly asked.

### The `pipecat` submodule

We carry patches to pipecat, so `.gitmodules` points at **our fork**,
`git@github.com:deepera/pipecat.git`, on branch `shuwa-main`. The name is **stable**: it does
not change when the patches are rebased onto a new upstream pipecat. What identifies the
pipecat a build used is the SHA the superproject records, reported as `PIPECAT_COMMIT` on the
Platform Settings page — not the branch name. (Before Round 0014 the branch was renamed to the
dograh-shuwa version of every round that touched pipecat; `shuwa-0.0.8` was the last of those.)
Each rebase leaves its predecessor behind as `archive/pre-rebase-round-NNNN`, locally and on the
fork, and those refs are **never deleted**: already-pushed superproject commits reach their
pipecat SHA only through them. Inside the submodule, `origin` is the fork (fetch and push) and
`upstream` is the read-only `dograh-hq` repository that bumps come from:

```bash
git -C pipecat remote add upstream https://github.com/dograh-hq/pipecat.git
git -C pipecat remote set-url --push upstream DISABLE
```

Remotes live in `.git/modules/pipecat/config` and are **not** cloned, so re-add `upstream`
in every fresh checkout. (`git submodule sync` resets `origin` to the `.gitmodules` URL —
it will not touch `upstream`.)

**Cloning now needs access to the fork.** The submodule moved from public HTTPS to private
SSH when the URL changed, so `git clone --recurse-submodules` of this repository — or of the
workspace superproject, which reaches pipecat through it — requires a GitHub account with
access to `deepera/pipecat` and a working SSH key. It used to work for anyone.

Pushing this repository never pushes submodule content: the superproject records only a
commit SHA. A pipecat commit must be pushed to the fork **before** the SHA referencing it is
committed here, or clones break with `reference is not a tree`. The recorded commit is
authoritative; the `branch` key in `.gitmodules` is provenance only, and
`git submodule update --remote` (which would move the pin to the branch tip) is not part of
any workflow here.

Prefer not to patch pipecat at all — carrying a patch means rebasing it onto every upstream
bump. See `agent/plans/2026-08-07/Round-0002/00-requirements-anthropic-llm.md` (I5) for a
worked example of retiring a "mandatory" patch that upstream had already fixed.

## Development Conventions (agent log)

- Keep the agent log focused on our fork's own changes.
- Do not create or modify files under `agent/reviews/` unless explicitly asked.
- When asked to review or simplify code, default to producing a review report first and do not modify code unless explicitly asked.
- Treat plans and review reports as durable project records, not transient scratch notes.
