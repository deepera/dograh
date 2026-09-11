"""This fork's own version marker, and the build provenance behind it.

Upstream's version lives in `api/pyproject.toml` and moves whenever we rebase onto
dograh-hq — 1.44.0 became 1.45.0 in Round 0006 without us releasing anything. This
is ours: it identifies what *this* deployment is running, and it is the single
source of truth. The UI does not carry a copy; it reads this from `/health`, which
it already fetches server-side to render the version in the sidebar.

Bump `SHUWA_VERSION` in a round that changes what is deployed.

The commit hashes cannot be discovered at runtime: `.dockerignore` excludes `.git`,
so the image contains no repository to ask. They arrive as build arguments —
declared as ARGs in `api/Dockerfile` and passed by `deploy/shuwa/Makefile` — and
are read back here from the environment.

"unknown" means the image was built without them, i.e. by a bare `docker build`
rather than `make build-api`. A `-dirty` suffix means the working tree had
uncommitted changes at build time, which `check-src` warns about but permits;
the hash alone would not have described the image.
"""

import os

SHUWA_VERSION = "shuwa-0.0.7"

UNKNOWN_COMMIT = "unknown"


def shuwa_commit() -> str:
    """Commit of the dograh-shuwa fork this image was built from."""
    return os.getenv("SHUWA_COMMIT") or UNKNOWN_COMMIT


def pipecat_commit() -> str:
    """Commit of the pipecat submodule this image installed."""
    return os.getenv("PIPECAT_COMMIT") or UNKNOWN_COMMIT
