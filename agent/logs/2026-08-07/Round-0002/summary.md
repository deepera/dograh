# Round 0002 Summary

## Description

Add Anthropic as a first-class LLM provider, verified end to end on a real voice call. Scope
grew during the round from "make two Claude models selectable" (the source document's framing)
to general Anthropic support, driven by two review passes and by live API testing that
contradicted two of the plan's own assumptions.

## Work done

### Requirements and review (`agent/plans/`, `agent/reviews/`)

- `00-requirements-anthropic-llm.md` — English restatement of `tmp/issue-a.md`, re-anchored to Dograh 1.44, then twice revised. Functional requirements R1–R7, implementation requirements I1–I6.
- Matching review report, two passes plus responses, ending **locked down**.

### Implementation

- **`api/services/configuration/registry.py`** — `ServiceProviders.ANTHROPIC`, the provider `Literal`, an `AnthropicLLMService` config class (default `claude-opus-5`, `ANTHROPIC_MODELS` ladder in `examples`, `allow_custom_input`), and the class added to the `LLMConfig` union. The union matters: `@register_llm` populates `REGISTRY` but not the discriminated union that request parsing uses.
- **`api/services/pipecat/service_factory.py`** — provider branch returning `AnthropicLLMService` with `settings=AnthropicLLMSettings(...)`, `retry_on_timeout=True`, a custom `AsyncAnthropic` client **only** when `base_url` points somewhere other than `api.anthropic.com`, and `_validate_runtime_service_url` on that URL. Plus `_anthropic_thinking_settings()`, which sends `thinking={"type":"disabled"}` for models known to accept it.
- **`api/services/configuration/check_validity.py`** — `_check_anthropic_api_key`, registered and added to the `service_config` pass-through tuple so it can see `base_url`.
- **`api/Dockerfile`** — `anthropic` added to the pipecat extras, which pins the SDK to `anthropic>=0.49.0,<1` rather than floating.
- **`api/tests/test_anthropic_llm_provider.py`** — 12 tests: config defaults, discriminator parsing, thinking sent/omitted per model, client selection by `base_url`, and validator behaviour.
- **`AGENTS.md`** — new *The `pipecat` submodule* section: fork push URL, the fact that it is not cloned, and the ordering rules for recording a submodule commit.

### Documentation

- `docs/shuwa/llm-providers/nownextai/00-initial-test.md` — the gateway evaluated and set aside.

## Verification

- 36 tests pass (Anthropic, AtlasCloud, model-config v2, Dograh-LLM suites) inside the rebuilt image.
- Provider registration confirmed in the running container: default `claude-opus-5`, ladder in `examples`, `allow_custom_input: True`.
- **Real voice call**: workflow 9 (duplicate of 2, LLM swapped to `claude-opus-4-8`, STT/TTS untouched), 104s over WebRTC through the demo app, Chromium fed an Azure-synthesized Japanese caller track. Run 183 completed; coherent multi-turn Japanese; every `POST /v1/messages` returned 200; usage recorded as `AnthropicLLMService#0|||claude-opus-4-8`.
- Workflow 9 left in place at the requester's instruction.

## Notes for future reference

- **Omitting `thinking` does not disable it.** Opus 5 and Fable 5 think by default: 4.13s vs 1.40s median TTFT, and at a low `max_tokens` the thinking consumes the reply budget. `thinking.type.enabled` is rejected on Claude 5 (it wants `adaptive`), and `claude-fable-5` rejects `disabled` outright.
- **The gate is an allow-list on purpose.** Sending the parameter to a model that refuses it is HTTP 400 on every request — in a voice agent, a call that never speaks. Omitting it merely leaves thinking on. When a gate can fail in both directions, pick the direction that keeps calls alive.
- **Measured tier order is not the intuitive one**: Haiku 0.95s → Opus 5 (thinking off) 1.40s → Sonnet 5 1.83s. Sonnet is the slowest of the three.
- **`thinking_tokens` never reaches `usage_info`** — the run record carries prompt/completion/cache tokens only, so that acceptance check is not observable at run level today.
- **Prompt caching is the open cost lever**: 105,158 prompt tokens in a 100-second call with zero cache reads, because the workflow system prompt is resent every turn.
- **A vendor error message can be actively misleading.** The gateway's `没有Quota` ("no quota, contact an administrator") is also what an unknown model id returns; a control request with an invented id is what settled it. Test the error, not just the request.
- Testing voice without a microphone: synthesize the caller with the workflow's own Azure TTS credentials into a 16 kHz mono WAV and run Chromium with `--use-file-for-fake-audio-capture`. Chromium loops the file, so late transcript repeats are the harness, not the agent.
