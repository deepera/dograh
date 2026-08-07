"""MiniMax TTS: optional GroupId, language_boost, and the pronunciation dictionary.

The payload tests drive `run_tts` against a stub session, because the request body is the
only thing that decides whether Japanese is read correctly.
"""

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from api.services.configuration.check_validity import UserConfigurationValidator
from api.services.configuration.registry import MiniMaxTTSConfiguration
from api.services.pipecat.minimax_text import (
    normalize_language_boost,
    parse_pronunciation_dict,
)
from api.services.pipecat.minimax_tts import MiniMaxOwnedSessionTTSService
from pipecat.frames.frames import ErrorFrame
from pipecat.services.minimax.tts import MiniMaxTTSSettings


class StubResponse:
    def __init__(self, body: bytes, status: int = 200):
        self._body = body
        self.status = status
        self.content = SimpleNamespace(iter_chunked=self._iter)

    async def _iter(self, _size):
        yield self._body

    async def text(self):
        return self._body.decode()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False


class StubSession:
    """Captures the outgoing request and replays a canned response."""

    def __init__(self, body: bytes = b'data: {"data": {"audio": "0000"}}\ndata: {"x": 1}\n'):
        self.captured = {}
        self._body = body
        self.closed = False

    def post(self, url, headers=None, json=None):
        self.captured = {"url": url, "body": json}
        return StubResponse(self._body)

    async def close(self):
        self.closed = True


async def _run(service):
    return [frame async for frame in service.run_tts("11玉です。", "ctx")]


def build(session, *, group_id="", **settings):
    service = MiniMaxOwnedSessionTTSService(
        api_key="k",
        group_id=group_id,
        base_url="https://api.minimax.io/v1/t2a_v2",
        aiohttp_session=session,
        sample_rate=8000,
        settings=MiniMaxTTSSettings(
            model="speech-2.8-hd", voice="Japanese_KindLady", speed=1.0, **settings
        ),
    )
    # start() is what normally sets this; run_tts is driven directly here.
    service._audio_sample_rate = 8000
    return service


@pytest.mark.asyncio
async def test_payload_carries_language_boost_and_dictionary_without_group_id():
    session = StubSession()
    await _run(
        build(
            session,
            language_boost="Japanese",
            pronunciation_dict=["11玉/juuichitama"],
        )
    )

    assert session.captured["url"] == "https://api.minimax.io/v1/t2a_v2"  # no ?GroupId=
    body = session.captured["body"]
    assert body["language_boost"] == "Japanese"
    assert body["pronunciation_dict"] == {"tone": ["11玉/juuichitama"]}


@pytest.mark.asyncio
async def test_blank_dictionary_is_not_sent():
    session = StubSession()
    await _run(build(session, language_boost="Japanese"))

    assert "pronunciation_dict" not in session.captured["body"]


@pytest.mark.asyncio
async def test_group_id_is_appended_when_configured():
    session = StubSession()
    await _run(build(session, group_id="grp-1"))

    assert session.captured["url"].endswith("?GroupId=grp-1")


@pytest.mark.asyncio
async def test_rejected_request_yields_an_error_not_silence():
    """MiniMax rejects with HTTP 200 and no data: blocks, which the parser skips over."""
    body = json.dumps(
        {"base_resp": {"status_code": 2013, "status_msg": "invalid params: language_boost"}}
    ).encode()
    session = StubSession(body=body)

    frames = await _run(build(session, language_boost="japanese"))

    errors = [f for f in frames if isinstance(f, ErrorFrame)]
    assert errors, "a rejected synthesis must not end silently"
    assert "2013" in errors[0].error and "language_boost" in errors[0].error


class TestHelpers:
    def test_full_width_separator_is_normalised(self):
        entries, rejected = parse_pronunciation_dict("11玉／juuichitama")
        assert entries == ["11玉/juuichitama"]
        assert rejected == []

    def test_blank_lines_ignored_and_malformed_reported(self):
        entries, rejected = parse_pronunciation_dict("11玉/juuichitama\n\n  \n東京 toukyou")
        assert entries == ["11玉/juuichitama"]
        assert rejected == ["東京 toukyou"]

    @pytest.mark.parametrize("value", ["japanese", "JAPANESE", " Japanese "])
    def test_language_boost_casing_is_corrected(self, value):
        assert normalize_language_boost(value) == "Japanese"

    def test_unknown_language_boost_passes_through(self):
        assert normalize_language_boost("Klingon") == "Klingon"


class TestConfiguration:
    def test_group_id_is_optional(self):
        config = MiniMaxTTSConfiguration(api_key="k")
        assert config.group_id == ""
        assert config.language_boost == ""
        assert config.pronunciation_dict == ""

    def test_model_fields_are_registered(self):
        fields = MiniMaxTTSConfiguration.model_fields
        assert not fields["group_id"].is_required()
        assert fields["pronunciation_dict"].json_schema_extra == {"multiline": True}


class TestValidation:
    def _config(self, **kwargs):
        return MiniMaxTTSConfiguration(api_key="k", **kwargs)

    def test_mainland_endpoint_still_requires_group_id(self):
        errors = UserConfigurationValidator()._validate_service(
            self._config(base_url="https://api.minimaxi.chat/v1/t2a_v2"), "tts"
        )
        assert errors and "group_id" in errors[0]["message"]

    def test_malformed_dictionary_line_is_named(self):
        errors = UserConfigurationValidator()._validate_service(
            self._config(pronunciation_dict="東京 toukyou"), "tts"
        )
        assert errors and "東京 toukyou" in errors[0]["message"]

    def test_key_check_accepts_status_zero(self):
        with patch("api.services.configuration.check_validity.httpx.post") as post:
            post.return_value = SimpleNamespace(
                status_code=200, json=lambda: {"base_resp": {"status_code": 0}}
            )
            assert UserConfigurationValidator()._check_minimax_api_key("minimax", "k") is True

    def test_key_check_rejects_group_mismatch(self):
        with patch("api.services.configuration.check_validity.httpx.post") as post:
            post.return_value = SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "base_resp": {"status_code": 1004, "status_msg": "token not match group"}
                },
            )
            with pytest.raises(ValueError, match="1004"):
                UserConfigurationValidator()._check_minimax_api_key("minimax", "k")

    def test_key_check_accepts_unknown_codes(self):
        """Quota and transient failures must not block a save."""
        with patch("api.services.configuration.check_validity.httpx.post") as post:
            post.return_value = SimpleNamespace(
                status_code=200,
                json=lambda: {"base_resp": {"status_code": 1002, "status_msg": "rate limit"}},
            )
            assert UserConfigurationValidator()._check_minimax_api_key("minimax", "k") is True
