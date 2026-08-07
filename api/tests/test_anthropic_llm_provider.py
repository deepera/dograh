import pytest
from pydantic import TypeAdapter

from api.services.configuration.check_validity import UserConfigurationValidator
from api.services.configuration.registry import (
    AnthropicLLMService,
    LLMConfig,
    ServiceProviders,
)
from api.services.pipecat.service_factory import create_llm_service_from_provider


def test_anthropic_llm_configuration_defaults():
    config = AnthropicLLMService(api_key="ant-key")

    assert config.provider == ServiceProviders.ANTHROPIC
    assert config.model == "claude-opus-5"
    assert config.base_url == "https://api.anthropic.com"


def test_anthropic_llm_discriminator_parses_llm_config():
    config = TypeAdapter(LLMConfig).validate_python(
        {
            "provider": "anthropic",
            "api_key": "ant-key",
            "model": "claude-opus-4-8",
            "base_url": "https://api.anthropic.com",
        }
    )

    assert isinstance(config, AnthropicLLMService)
    assert config.model == "claude-opus-4-8"


@pytest.mark.parametrize(
    "model",
    ["claude-opus-5", "claude-sonnet-5", "claude-haiku-4-5", "claude-opus-4-8"],
)
def test_thinking_is_disabled_for_supported_models(model):
    """Part of the Claude 5 family thinks by default, which costs seconds of
    time-to-first-token in a call. The parameter must reach the service settings."""
    service = create_llm_service_from_provider(
        ServiceProviders.ANTHROPIC.value, model, "ant-key"
    )

    assert service._settings.thinking.type == "disabled"


@pytest.mark.parametrize("model", ["claude-fable-5", "claude-something-unreleased"])
def test_thinking_is_omitted_for_models_that_reject_it(model):
    """claude-fable-5 answers `thinking.disabled` with HTTP 400, and the model field
    accepts free text — so an unrecognised id must leave the parameter unset rather than
    make every request fail."""
    service = create_llm_service_from_provider(
        ServiceProviders.ANTHROPIC.value, model, "ant-key"
    )

    assert not getattr(service._settings.thinking, "type", None)


def test_base_url_override_builds_a_custom_client():
    service = create_llm_service_from_provider(
        ServiceProviders.ANTHROPIC.value,
        "claude-opus-4-8",
        "ant-key",
        base_url="https://api.funcloud.ai",
    )

    assert str(service._client.base_url).rstrip("/") == "https://api.funcloud.ai"


def test_default_base_url_uses_the_sdk_client():
    service = create_llm_service_from_provider(
        ServiceProviders.ANTHROPIC.value,
        "claude-opus-4-8",
        "ant-key",
        base_url="https://api.anthropic.com",
    )

    assert "api.anthropic.com" in str(service._client.base_url)


def test_api_key_validation_rejects_a_bad_key(monkeypatch):
    class FakeResponse:
        status_code = 401

    monkeypatch.setattr(
        "api.services.configuration.check_validity.httpx.get",
        lambda *a, **k: FakeResponse(),
    )
    with pytest.raises(ValueError, match="Invalid Anthropic API key"):
        UserConfigurationValidator()._check_anthropic_api_key("model", "bad-key")


def test_api_key_validation_requires_a_model_list_from_the_official_api(monkeypatch):
    """A 200 is not proof: gateways have been seen answering 200 with an error body."""

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"code": -1, "code_msg": "path no route"}

    monkeypatch.setattr(
        "api.services.configuration.check_validity.httpx.get",
        lambda *a, **k: FakeResponse(),
    )
    with pytest.raises(ValueError, match="unexpected response"):
        UserConfigurationValidator()._check_anthropic_api_key("model", "ant-key")
