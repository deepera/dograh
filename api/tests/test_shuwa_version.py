"""The fork's version marker and build provenance, as reported by /health.

The UI has no copy of these — it renders whatever /health says — so the contract
tested here is what the sidebar and the Platform Settings page display.
"""

import importlib

import pytest

from api.routes.main import HealthResponse


def _reload_version_module(monkeypatch, **env):
    """Re-import the module so module-level reads of the environment take effect."""
    for key in ("SHUWA_COMMIT", "PIPECAT_COMMIT"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    import api.shuwa_version as module

    return importlib.reload(module)


def test_version_has_the_shuwa_form():
    from api.shuwa_version import SHUWA_VERSION

    assert SHUWA_VERSION.startswith("shuwa-")
    major, minor, patch = SHUWA_VERSION.removeprefix("shuwa-").split(".")
    assert all(part.isdigit() for part in (major, minor, patch))


def test_commits_come_from_the_build_environment(monkeypatch):
    module = _reload_version_module(
        monkeypatch,
        SHUWA_COMMIT="6402956a1977422ecdecfe4d144a68d13d8d2711",
        PIPECAT_COMMIT="c6cffed023a91c0ba35895a30b9e858df916e467",
    )
    assert module.shuwa_commit() == "6402956a1977422ecdecfe4d144a68d13d8d2711"
    assert module.pipecat_commit() == "c6cffed023a91c0ba35895a30b9e858df916e467"


@pytest.mark.parametrize("value", ["", None])
def test_commits_are_unknown_without_build_args(monkeypatch, value):
    """A bare `docker build` passes no build args; .dockerignore excludes .git, so
    there is nothing to fall back to. Saying so beats reporting a wrong commit."""
    env = {} if value is None else {"SHUWA_COMMIT": value, "PIPECAT_COMMIT": value}
    module = _reload_version_module(monkeypatch, **env)
    assert module.shuwa_commit() == "unknown"
    assert module.pipecat_commit() == "unknown"


def test_health_response_requires_the_shuwa_fields():
    """They are required rather than optional: an image that cannot report them is
    one whose provenance we could not show, and that should fail loudly here."""
    for field in ("shuwa_version", "shuwa_commit", "pipecat_commit"):
        assert field in HealthResponse.model_fields
        assert HealthResponse.model_fields[field].is_required()


def test_health_reports_them(monkeypatch):
    """End to end through the route, mounted on a bare app like the CORS tests do —
    the full application would need a database and redis to start."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.routes.main import router

    monkeypatch.setenv("SHUWA_COMMIT", "deadbeefcafe")
    monkeypatch.setenv("PIPECAT_COMMIT", "feedfacebeef")
    import api.shuwa_version as module

    importlib.reload(module)

    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    body = TestClient(app, raise_server_exceptions=False).get("/api/v1/health").json()

    assert body["shuwa_version"].startswith("shuwa-")
    # The route imports the helpers at call time, so the reloaded module is what
    # answers — the same path a redeployed container takes.
    assert body["shuwa_commit"] == "deadbeefcafe"
    assert body["pipecat_commit"] == "feedfacebeef"
