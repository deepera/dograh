# Round 0008 Summary

## Description

The fork gets a version of its own — `shuwa-0.0.4` — shown beside upstream's everywhere the version appears, and a Platform Settings section that reports what is actually deployed: both versions and the commits of `dograh-shuwa` and `pipecat` the running image was built from.

## Work done

- **`api/shuwa_version.py`** (new) — `SHUWA_VERSION`, plus `shuwa_commit()` / `pipecat_commit()` reading what the build baked in. The single source of truth; nothing else holds a copy.
- **`api/routes/main.py`** — `/health` reports `shuwa_version`, `shuwa_commit`, `pipecat_commit`. Required fields, not optional: an image that cannot say what it is should fail loudly.
- **`api/Dockerfile`** — `ARG SHUWA_COMMIT` / `ARG PIPECAT_COMMIT` → `ENV`. Declared, because Docker discards a `--build-arg` for an undeclared ARG in silence.
- **`deploy/shuwa/Makefile`** (workspace repository) — passes both, with `-dirty` when the tree has uncommitted changes.
- **`ui/src/lib/version.ts`** (new) — `formatVersion()` and `shortCommit()`, so the format lives in one place.
- **`ui/…/api/config/version/route.ts`**, **`AppConfigContext.tsx`** — carry the three fields from `/health` to components. The fork's fields are typed locally rather than in `src/client/types.gen.ts`, which is regenerated and would silently lose a hand-edit.
- **`AppSidebar.tsx`** — `v1.45.0 (shuwa-0.0.4)`.
- **`overview/page.tsx`** — the welcome card renders `VersionSection` itself, so the overview and Platform Settings show the same block rather than two renderings of the same facts.
- **`VersionSection.tsx`** (new) + **`settings/page.tsx`** — the first card on Platform Settings.
- **`AGENTS.md`** — a "The fork's version" section: what to bump, when, and why the commits are build arguments.

## Verification

```
unit      6 API tests (form, env, defaults, required fields, /health end to end)
          6 UI tests (formatVersion, shortCommit — including the -dirty case)
suite     2040 passed / 32 failed, same pre-existing failures as Round 0007
build     next build clean; ARGs verified in a real image, first as
          6402956a…-dirty (pre-commit), then clean as d71a04b8…
stub      throwaway UI + stub backend → fields arrive at /api/config/version
          stub without the fields → "unknown", and the sidebar drops the parenthetical
live      /health and the public /api/config/version report shuwa-0.0.4 and
          shuwa_commit d71a04b8… — the commit that is on the fork remote
```

The stub test is what proves the UI half, since the browser never calls `/api/v1/health` directly — it only ever reads the Next route, which proxies it server-side.

## Design notes

**"Everywhere" was one place, then three.** The version was rendered in exactly one component (`AppSidebar`); `config.apiVersion` existed but was never displayed. The welcome card and the Platform Settings card followed within the round. Both additions were nearly free because the format lives in `formatVersion()` and the detailed block in `VersionSection`, so a fourth site is a one-line import rather than a fourth chance to disagree.

**UI and API versions are listed separately** because they are two images and can differ — which they did on arrival: the deployed UI was still the pre-rebase 1.44.0 while the API was 1.45.0. That is why the requirement's example read 1.44.0. This deploy brought them level, and the card now says so when they diverge.

**`unknown` degrades quietly.** A UI built from this fork still works against an API that predates these fields, and the sidebar shows `v1.45.0` rather than `v1.45.0 (unknown)`.

## Notes for later

- **The first deploy of this round recorded `6402956a…-dirty`**, since it preceded the commit. Rebuilt afterwards, so the running image now names `d71a04b8`, which exists on the remote. The lesson generalises: deploy after committing, or the card points at a commit that does not contain the feature.
- **Bump `SHUWA_VERSION` in the round that changes what is deployed.** It will not bump itself, and nothing checks that it moved.
- **`npm run generate-client` will add the three fields to `types.gen.ts`** next time it runs against a live backend; the local type in the route can then be dropped.
- **The commits describe the api image only.** The UI is a separate image; a UI-only rebuild leaves these hashes describing the older API build, which is precisely why the card lists the two main versions separately.
