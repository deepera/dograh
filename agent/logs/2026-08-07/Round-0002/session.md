# Round 0002: Add support for Anthropic LLM models

## User Prompts

### Review and refine the requirements file

The requirements described in the `tmp/issue-a.md` file. It is written in Chinese. Please review the requirements and rewrite it in English. The output file will be named `00-requirements-anthropic-llm.md` under the subpath for this round under `agent/plans`. Note that the original requirements is based on a previous version of dograh. You need to check if it is still valid for the current version of shuwa-dograh (shuwa-main branch) and if not, update it.

### Review the requirements

I would like to have a general support for Anthropic LLM models in dograh. Use your knowledge about the models to purposefully and systematically review the requirements and refine them. Write your review in the `00-requirements-anthropic-llm.md` file in the subpath for this round under `agent/reviews`.

After my confirmation, update the plan in response to the review.

### Test API Key for Anthropic LLM models

Before we can implement the plan, we need to test whether we can use the following API keys for Anthropic LLM models:

```
<gateway token — redacted, see tmp/round-0002-api-keys.txt>
```

It is supposed to support the following models:

- Claude Opus 4.6
- Claude Opus 4.7
- Claude Opus 4.8
- Claude Sonnet 5

Test the API key by sending a test request to the API. If successful, further test if it can support our usage in voice agents.

### Document the previous test results

From your test results, we have learned that the API key is not the official Anthropic API key. It requires a specific endpoint with different parameters. Since this round we will focus on the official Anthropic LLM models, let's document the previous test results in `docs/shuwa/llm-providers/nownextai/00-initial-test.md` file for future reference.

### Test another API key for Anthropic LLM models

```
<official Anthropic API key — redacted, see tmp/round-0002-api-keys.txt>
```

This is the official Anthropic API key. Test the API key by sending a test request to the API. If successful, further test if it can support our usage in voice agents.

### Update the plan according to the test results

Based on the test results, update the plan, review the updated plan, and update the plan in response to the review.

### Implement the plan and test the implementation

Implement the plan and test the implementation by a real voice agent. Copy the voice agent with ID 2, set the LLM model to Claude Opus 4.8 (keep the other settings unchanged), and test the voice agent with no more than 120 seconds of conversation. The purpose is to verify if the Anthropic LLM models can also work in voice agents. After the test, do not delete the voice agent. I will test the voice agent later.

### Push destination for the pipecat submodule

I have already forked pipecat to deepera/pipecat. Set it to the push destination for pipecat submodule.

### Commit the round

commit the round

## Summary

**Requirements.** The Chinese source (`tmp/issue-a.md`, written against Dograh 1.42) held up
in outline but not in detail against 1.44: the service-construction dispatch had moved to
`create_llm_service_from_provider`, the validator needed the `service_config` pass-through to
see `base_url`, the SDK belonged in pipecat's `anthropic` extra rather than a bare
`pip install`, and the source's SSRF-unguarded `base_url` had to go through
`_validate_runtime_service_url` like every other provider. Its one *mandatory* item — a patch
to pipecat's Anthropic adapter against a `KeyError: 'role'` — was obsolete: upstream handles
thought blocks in `_from_anthropic_specific_message`, landed 2025-12-02 and refined
2026-07-31, both already in the pinned submodule and both predating the source document.
Retiring it removed the only change that would have forced a private pipecat fork.

Two review passes widened the scope. The first found that the plan covered one execution path
of five — the configured LLM also drives variable extraction, voicemail detection, QA analysis
and text chat, none of which use structured output — and that function-call acceptance ignored
interruption, where Anthropic's `tool_use`/`tool_result` pairing is strict.

**Testing found the assumptions wrong, twice.** A gateway key (NowNextAI/FunCloud, fronting
Bedrock) failed with `没有Quota` for every model; a control with an invented model id returned
the identical message, which proved the error says nothing about model names — the ids needed a
`global.anthropic.` prefix. That misread nearly became a vendor escalation. Findings are in
`docs/shuwa/llm-providers/nownextai/00-initial-test.md`.

The official key then overturned the plan's own claim that omitting `thinking` leaves it
disabled: Opus 5 and Fable 5 think by default, costing 4.13s vs 1.40s median TTFT, and at
`max_tokens=64` thinking ate 53 of them and truncated the reply. Measured ladder: Haiku 0.95s,
Opus 5 (thinking off) 1.40s, Sonnet 5 1.83s — so Sonnet is not the balance point the plan
assumed. The second review then caught that the fix as written was a deny-list, whose failure
mode is HTTP 400 on every request — a call that never speaks — and it was inverted to an
allow-list that degrades to "might think" instead.

**Implementation** is the five plumbing edits plus the thinking gate, with 12 tests pinning the
parameter against a pipecat bump. Verified by a real 104s WebRTC call on a duplicate of agent 2
(id 9, Claude Opus 4.8, STT/TTS unchanged), with Chromium fed an Azure-synthesized Japanese
caller track since the host has neither microphone nor TTS. Run 183 completed clean, coherent
multi-turn Japanese, every `/v1/messages` a 200.

Two gaps the run exposed: `thinking_tokens` never reaches `usage_info`, so the acceptance check
for it is not observable at run level (the unit tests assert the setting instead); and 105,158
prompt tokens in 100 seconds with zero cache reads, which is the concrete cost case for the
deferred prompt-caching follow-up.
