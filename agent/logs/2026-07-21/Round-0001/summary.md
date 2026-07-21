# Round 0001 Summary

## Description

Fix the LLM completion failure on `gpt-5.4-mini` (`reasoning_effort='minimal'`
unsupported) and make `reasoning_effort` / `verbosity` user-configurable from the Web
UI's LLM model-configuration dialog.

## Root cause

`api/services/pipecat/service_factory.py` hard-coded
`extra={"reasoning_effort":"minimal","verbosity":"low"}` for any OpenAI model matching
`"gpt-5"`. pipecat merges `extra` verbatim into the `chat/completions` request, and
`gpt-5.4-mini` rejects `minimal` → 400.

## Changes

Code (in the `dograh-shuwa` fork):
- `api/services/configuration/registry.py` — `OpenAILLMService` gains
  `reasoning_effort` (enum: auto/minimal/none/low/medium/high/xhigh, default `auto`)
  and `verbosity` (enum: auto/low/medium/high, default `low`).
- `api/services/pipecat/service_factory.py` — removed the hard-code; added
  `_is_openai_reasoning_model`; threaded `reasoning_effort`/`verbosity` from the config
  through `create_llm_service` → `create_llm_service_from_provider`; builds `extra`
  only from set, non-`auto` values.
- `ui/src/components/ServiceConfigurationForm.tsx` — display labels for the two new
  schema-driven dropdowns ("Auto (model default)", "None (no reasoning)").

Agent records:
- `agent/plans/2026-07-21/Round-0001/00-how-to-reproduce-bug.md`
- `agent/plans/2026-07-21/Round-0001/01-analysis-and-solution.md` (rev 3)
- `agent/reviews/2026-07-21/Round-0001/01-analysis-and-solution-review.md`

## Key finding

Fixing `minimal` revealed a second OpenAI constraint: gpt-5.4-mini rejects any
non-`none` `reasoning_effort` when the request carries **function tools** (which all
voice agents send). Empirically, only `auto` (omit) or `none` work with tools;
`verbosity` is unaffected. The default was therefore set to `auto` (was `low` in the
agreed plan). See plan §8.

## Verification

- Rebuilt `shuwa/dograh-api:latest` and `shuwa/dograh-ui:latest`, redeployed via
  `deploy/shuwa`.
- The reproduction from `00-how-to-reproduce-bug.md` now returns a real assistant turn
  and no completion 400 in the API logs; public site healthy.

## Notes for future reference

- Open decision for the user: prefer `none` (lowest latency on gpt-5.4-mini) over
  `auto` as the default? `none` may be invalid on older gpt-5 models, hence `auto`.
- Not committed to `origin` yet; push is a separate explicit step.
- A larger future option: drive OpenAI via the `/v1/responses` API to allow real
  reasoning effort together with tools (pipecat-level change, out of scope).
- The UI client (`ui/src/client/types.gen.ts`) was **not** regenerated — the form is
  runtime-schema-driven, so the dropdowns work without it; regenerate for TS type
  parity in a later round if desired.
