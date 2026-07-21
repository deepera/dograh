# Round 0001: Fixing a bug related to calling LLM

## User Prompts

### Reproduce the bug

Use the user and password from the `deploy/shuwa/.env` file to login to the Web UI or call the API directly.

We have configured the models from the Web UI to use the `gpt-5.4-mini` model. When we do a call test to any voice agent, the conversation will stop at this error message:

```
Pipeline Error
Error during completion: Error code: 400 - {'error': {'message': "Unsupported value: 'reasoning_effort' does not support 'minimal' with this model. Supported values are: 'none', 'low', 'medium', 'high', and 'xhigh'.", 'type': 'invalid_request_error', 'param': 'reasoning_effort', 'code': 'unsupported_value'}}
```

See if you can reproduce the bug via API call only. Just reproduce the bug, don't attempt to analyze it or fix it.

Record how to reproduce the error and the concrete process in `00-how-to-reproduce-bug.md` under the subpath for this round under `agent/plans`.

### Analyze the root cause of the bug

Analyze the root cause of the bug and propose solutions. We would like to not only fix the bug, but also allow the user to choose the value for the `reasoning_effort` parameter on the Web UI in the dialog box for the LLM model configuration.

You may discuss with me about the analysis and propose solutions. After we agree on the solution, you will write a document `01-analysis-and-solution.md` under the subpath for this round under `agent/plans`.

After my confirmation, you will review the analysis and solution and write a document `01-analysis-and-solution-review.md` under the subpath for this round under `agent/reviews`.

Update the plan according to the review and finalize it.

### Implement the solution

Implement the solution based on the plan. Test by yourself and make sure the bug is fixed before asking me to test it on the Web UI. You can build the docker image and restart the container in the `deploy/shuwa` directory to test the changes.

## Assistant Summary

Fixed the LLM completion bug and made `reasoning_effort` (plus `verbosity`)
user-configurable from the Web UI, across four steps:

1. **Reproduced** the bug via API only (no WebRTC): a text-chat session on the
   gpt-5.4-mini agent triggers the `reasoning_effort='minimal'` 400 in the API logs.
   Steps recorded in `agent/plans/2026-07-21/Round-0001/00-how-to-reproduce-bug.md`.
2. **Analyzed** the root cause — `service_factory.py` hard-coded
   `extra={"reasoning_effort":"minimal","verbosity":"low"}` for any `"gpt-5"` model,
   forwarded verbatim by pipecat. Agreed a design (configurable dropdowns, OpenAI-
   scoped, pass-through) and wrote `01-analysis-and-solution.md`. No pipecat fork
   needed (its `extra` dict is a generic pass-through).
3. **Reviewed** the plan (`agent/reviews/.../01-analysis-and-solution-review.md`),
   folded the [Medium] direct-caller finding and [Low] items back into the plan
   (rev 2), and appended a response summary to the review.
4. **Implemented**: added `reasoning_effort`/`verbosity` fields to `OpenAILLMService`
   (`registry.py`), threaded them through `create_llm_service` /
   `create_llm_service_from_provider` with a `_is_openai_reasoning_model` gate
   (`service_factory.py`), and added UI display labels
   (`ServiceConfigurationForm.tsx`). The form is schema-driven, so the dropdowns
   render from the runtime `/defaults` schema with no other UI changes.

**Key finding during testing (plan rev 3, §8):** fixing `minimal` exposed a second
OpenAI constraint — gpt-5.4-mini rejects any non-`none` `reasoning_effort` when the
request carries function tools (all voice agents). Empirically only `auto`
(omit) / `none` work with tools; `verbosity` is unaffected. So the agreed `low`
default was changed to **`auto`** (universally safe); `verbosity` default stays `low`.

**Verified**: rebuilt the self-built `shuwa/*` images and redeployed; the reproduction
now returns a real assistant turn with no completion 400. Handed to the user to test
the dropdowns + a call test on the Web UI. Left open for the user: whether to prefer
`none` (lowest latency on gpt-5.4-mini) over `auto` as the default.