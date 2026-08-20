# Round 0008: A version of our own, and the build behind it

## User Prompts

### Add a subversion and show it

Start a new round for the following requirements:

1. Add a global subversion in the form of "shuwa-*.*.*", the current version should be bump to "shuwa-0.0.4".
2. In the web ui, show the subversion along with the main version everywhere in the form of "MAIN_VERSION (SUB_VERSION)". For example, in the top-left corner, the current version should be shown as "v1.44.0 (shuwa-0.0.4)".
3. In the Platform Settings page, add a section as the first section to show the complete version information including the main version, sub version and the commit hashes of both dograh-shuwa and pipecat.

Assistant: Done, with two findings that shaped the design.

**The version is reported, not copied.** `SHUWA_VERSION` lives in one new file, `api/shuwa_version.py`, and reaches the browser through `/health` — which the UI already fetches server-side to render the sidebar. The UI therefore has no second copy to drift.

**The commits cannot be discovered at runtime.** `.dockerignore` excludes `.git`, so the image contains no repository. They arrive as build arguments, declared as `ARG`s in `api/Dockerfile` and passed by `deploy/shuwa/Makefile`, with a `-dirty` suffix when the tree had uncommitted changes. The `ARG` declarations are the point: Docker discards a `--build-arg` for an ARG a Dockerfile does not declare, silently and with a successful build — this workspace has shipped two wrong images that way.

**"Everywhere" turned out to be one place.** Reconnaissance found a single render site (`AppSidebar.tsx`); `config.apiVersion` was computed but never displayed. The formatting still went into a shared `formatVersion()` helper so a second site cannot drift, and it omits the parenthetical when the sub version is unknown — "(unknown)" would read as a fault in the version rather than in the connection.

**The settings card lists the UI and API versions separately**, because they can genuinely disagree, and they did: the deployed UI was still the pre-rebase 1.44.0 build while the API had moved to 1.45.0. That is why the example in the requirement said 1.44.0.

Verified without touching the live stack: a throwaway UI container against a stub backend returned the fields through `/api/config/version`, and returned `unknown` when the stub omitted them. API suite 2040 passed / 32 failed — the same pre-existing failures. 6 new API tests, 6 new UI tests, `next build` clean.

### Deploy

deploy all

Assistant: Both images rebuilt and both containers recreated.

```
/health     shuwa_version shuwa-0.0.4 · shuwa_commit 6402956a…-dirty · pipecat_commit c6cffed0…
public UI   /api/config/version → v1.45.0 (shuwa-0.0.4)
paths       api/v1/health 200 · /settings 307 (login) · oshimaya/ 200
```

The sidebar reads **v1.45.0 (shuwa-0.0.4)** rather than the 1.44.0 of the example, because this deploy also brought the UI image in line with the API after Round 0006's rebase.

The recorded commit is Round 0007's plus `-dirty`, this round being uncommitted at deploy time. Accurate, and the card says so — but it points at a commit that does not contain this feature, so a rebuild after committing is worth doing.

### Commit

commit the round

Assistant: Committed. The `deploy/shuwa/Makefile` change belongs to the workspace repository, so it is a second commit there. The submodule pin was deliberately left unmoved until the fork commit is pushed, or a clone could not resolve it.

### The welcome card too

Let's also show the version information in the welcome card of the overview page. Amend the commit.

Assistant: Added to `overview/page.tsx`, under the card's description, through the same `formatVersion()` helper as the sidebar — which is why it cost three lines and cannot say something different from the sidebar. The fork commit was amended; the workspace one needed no change, since it holds only the Makefile and the ingress-side documentation. The UI image was rebuilt, so `next build` typechecked it.

This is the second display site, and the reason the formatting was put in a helper when there was only one.

### Push, deploy, then the detailed block instead

I have pushed both. Deploy all. → I actually would like to show the detailed version in the welcome section as in the Settings page. Amend the commit again.

Assistant: Deployed first: both images rebuilt from the pushed commit and both containers recreated, so `/health` reports `shuwa_commit d71a04b8…` — clean, no `-dirty`, and resolvable on the remote.

Then the welcome card changed from the one-line string to **`VersionSection` itself** — the same component the Platform Settings page renders, so the two cannot show different things and a future change lands in one file.

Amending this time had consequences worth recording, both of which `AGENTS.md` warns about: the commit was **already pushed**, so the fork needs a force-push, and the workspace's pin commit recorded the old SHA, which the amend orphans. The pin was amended to the new one. Push the fork first, then the workspace, or a clone cannot resolve the pin.
