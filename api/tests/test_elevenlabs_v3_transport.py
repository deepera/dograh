"""ElevenLabs v3 models must take the HTTP transport, not the realtime WebSocket.

The WebSocket endpoints reject the v3 family with a bodiless 403, so the factory
routes those models to ElevenLabsHttpTTSService. These tests cover the routing,
the settings that travel with it, and the two ways the HTTP path differs from the
WebSocket one in production: the `previous_text` parameter v3 rejects, and the
output format derived from the transport's sample rate.
"""

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from api.services.configuration.registry import (
    ElevenlabsTTSConfiguration,
    ServiceProviders,
)
from api.services.pipecat.audio_config import AudioConfig
from api.services.pipecat.elevenlabs_tts import ElevenLabsOwnedSessionHttpTTSService
from api.services.pipecat.service_factory import (
    _is_elevenlabs_v3_model,
    create_tts_service,
)

HTTP_SERVICE = "api.services.pipecat.service_factory.ElevenLabsOwnedSessionHttpTTSService"
WS_SERVICE = "api.services.pipecat.service_factory.ElevenLabsTTSService"
# The factory creates the session before handing it to the service; constructing a
# real one needs a running loop and would leak an unclosed session into the suite.
SESSION = "api.services.pipecat.service_factory.aiohttp.ClientSession"


def _audio_config() -> AudioConfig:
    return AudioConfig(transport_in_sample_rate=8000, transport_out_sample_rate=8000)


def _config(model: str, base_url: str = "https://api.elevenlabs.io", **overrides):
    """A user config shaped like the ones the factory really receives.

    Deliberately a SimpleNamespace without `stability` unless a test adds it —
    that is the shape of the existing fixtures, and a bare attribute access on
    the factory side would raise AttributeError at pipeline build time.
    """
    fields = {
        "provider": ServiceProviders.ELEVENLABS.value,
        "api_key": "test-key",
        "model": model,
        "voice": "test-voice",
        "speed": 1.0,
        "base_url": base_url,
    }
    fields.update(overrides)
    return SimpleNamespace(tts=SimpleNamespace(**fields))


def _build(model: str, **kwargs):
    """Construct through the factory with both service classes patched.

    Patching rather than isinstance-checking a real instance: a real HTTP service
    also builds a real aiohttp.ClientSession, which wants a running event loop and
    would otherwise leak an unclosed session into the suite.
    """
    with patch(HTTP_SERVICE) as http_cls, patch(WS_SERVICE) as ws_cls, patch(SESSION):
        create_tts_service(_config(model, **kwargs), _audio_config())
    return http_cls, ws_cls


# --- routing ---------------------------------------------------------------


@pytest.mark.parametrize(
    "model",
    ["eleven_v3_conversational", "eleven_v3", "  Eleven_V3_Conversational  "],
)
def test_v3_models_take_the_http_transport(model):
    http_cls, ws_cls = _build(model)
    assert http_cls.called, f"{model!r} should route to the HTTP service"
    assert not ws_cls.called


@pytest.mark.parametrize(
    "model", ["eleven_flash_v2_5", "eleven_turbo_v2_5", "eleven_multilingual_v2"]
)
def test_non_v3_models_keep_the_websocket_transport(model):
    http_cls, ws_cls = _build(model)
    assert ws_cls.called, f"{model!r} should stay on the WebSocket service"
    assert not http_cls.called


def test_predicate_tolerates_none_and_blank():
    assert not _is_elevenlabs_v3_model("")
    assert not _is_elevenlabs_v3_model(None)  # type: ignore[arg-type]


# --- base_url --------------------------------------------------------------


def test_http_transport_gets_an_https_base_url_without_a_trailing_slash():
    """The WebSocket normalization does both rewrites; the HTTP path needs neither
    the wss:// scheme nor the trailing slash it would have stripped."""
    http_cls, _ = _build(
        "eleven_v3_conversational",
        base_url="https://api.eu.residency.elevenlabs.io/",
    )
    base_url = http_cls.call_args.kwargs["base_url"]
    assert base_url == "https://api.eu.residency.elevenlabs.io"


def test_websocket_transport_still_gets_a_wss_url():
    _, ws_cls = _build("eleven_flash_v2_5")
    assert ws_cls.call_args.kwargs["url"].startswith("wss://")


# --- settings --------------------------------------------------------------


def test_http_settings_carry_voice_model_and_speed():
    http_cls, _ = _build("eleven_v3_conversational", speed=1.25)
    settings = http_cls.call_args.kwargs["settings"]
    assert settings.voice == "test-voice"
    assert settings.model == "eleven_v3_conversational"
    assert settings.speed == 1.25


def test_voice_id_is_split_from_the_legacy_name_form():
    http_cls, _ = _build("eleven_v3_conversational", voice="Alice - abc123")
    assert http_cls.call_args.kwargs["settings"].voice == "abc123"


@pytest.mark.parametrize(
    "model,patch_target,expected",
    [
        ("eleven_v3_conversational", HTTP_SERVICE, 0.5),
        ("eleven_flash_v2_5", WS_SERVICE, 0.5),
    ],
)
def test_stability_reaches_both_transports(model, patch_target, expected):
    with patch(HTTP_SERVICE) as http_cls, patch(WS_SERVICE) as ws_cls, patch(SESSION):
        create_tts_service(_config(model, stability=expected), _audio_config())
    cls = http_cls if patch_target == HTTP_SERVICE else ws_cls
    assert cls.call_args.kwargs["settings"].stability == expected


@pytest.mark.parametrize(
    "model,uses_http", [("eleven_v3_conversational", True), ("eleven_flash_v2_5", False)]
)
def test_stability_defaults_to_one_when_the_config_omits_it(model, uses_http):
    """Configs reaching the factory are not always pydantic models; a missing
    attribute must not raise, and must not resurrect the old hard-coded 0.8."""
    http_cls, ws_cls = _build(model)
    cls = http_cls if uses_http else ws_cls
    assert cls.call_args.kwargs["settings"].stability == 1.0


def test_configuration_default_stability_is_one():
    assert ElevenlabsTTSConfiguration(api_key="test-key").stability == 1.0


def test_v3_models_are_offered_in_the_model_menu():
    examples = ElevenlabsTTSConfiguration.model_fields["model"].json_schema_extra[
        "examples"
    ]
    assert "eleven_v3_conversational" in examples


# --- previous_text: the parameter v3 rejects -------------------------------


class _FakeHttpResponse:
    """Minimal aiohttp response stand-in; the 400 makes run_tts bail after posting."""

    status = 400

    async def text(self):
        return "rejected"

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeHttpSession:
    """Records the JSON payload of each POST."""

    def __init__(self):
        self.payloads: list[dict] = []
        self.closed = False

    def post(self, url, json=None, headers=None, params=None):
        self.payloads.append(json)
        return _FakeHttpResponse()

    async def close(self):
        self.closed = True


async def _payload_after_a_previous_sentence(service_cls, model: str) -> dict:
    """Run one utterance with _previous_text already set, as it is mid-turn."""
    session = _FakeHttpSession()
    service = service_cls(
        api_key="test-key",
        aiohttp_session=session,
        settings=service_cls.Settings(voice="test-voice", model=model),
    )
    service._previous_text = "はい、大嶌屋でございます。"
    async for _ in service.run_tts("いちごを三箱ですね。", "ctx-1"):
        pass
    return session.payloads[0]


@pytest.mark.asyncio
async def test_previous_text_is_never_sent_for_v3():
    """ElevenLabs answers 400 unsupported_model when previous_text accompanies
    eleven_v3_conversational. Pipecat suppresses it only for the exact string
    "eleven_v3", so without this subclass every sentence after the first in a
    turn fails and the agent truncates itself mid-answer."""
    payload = await _payload_after_a_previous_sentence(
        ElevenLabsOwnedSessionHttpTTSService, "eleven_v3_conversational"
    )
    assert "previous_text" not in payload
    assert payload["model_id"] == "eleven_v3_conversational"


@pytest.mark.asyncio
async def test_the_session_is_closed_on_cleanup():
    session = _FakeHttpSession()
    service = ElevenLabsOwnedSessionHttpTTSService(
        api_key="test-key",
        aiohttp_session=session,
        settings=ElevenLabsOwnedSessionHttpTTSService.Settings(
            voice="test-voice", model="eleven_v3_conversational"
        ),
    )
    await service.cleanup()
    assert session.closed, "the factory owns this session; leaking it leaks an FD per call"


# --- sample rate -----------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "sample_rate,expected", [(8000, "pcm_8000"), (16000, "pcm_16000")]
)
async def test_output_format_follows_the_transport_sample_rate(sample_rate, expected):
    """The factory deliberately does not pass sample_rate, so the service takes it
    from the StartFrame — which is what keeps the phone path at 8 kHz."""
    from pipecat.pipeline.worker import PipelineParams
    from pipecat.tests.utils import run_test

    service = ElevenLabsOwnedSessionHttpTTSService(
        api_key="test-key",
        aiohttp_session=_FakeHttpSession(),
        settings=ElevenLabsOwnedSessionHttpTTSService.Settings(
            voice="test-voice", model="eleven_v3_conversational"
        ),
    )
    await run_test(
        service,
        frames_to_send=[],
        pipeline_params=PipelineParams(audio_out_sample_rate=sample_rate),
    )
    assert service._output_format == expected
