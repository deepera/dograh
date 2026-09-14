# Round 0012 Summary

## Description

A node transition the model emitted together with text is deferred until the bot stops speaking. When that text is whitespace only — which TTS drops — nothing ever stops, the transition waits, and the next completion discards it: the caller hears silence until they speak again (phone run 592, 2026-09-14, eight seconds after 「はい」). Whitespace no longer counts as generated text. A second, smaller change stops a transition from running once the call is ending, which the first change exposed: the completion run in the end node could call the end-call transition and replay a second goodbye.

## Changes

| File | Change |
|---|---|
| `pipecat/src/pipecat/services/openai/base_llm.py` | `text_generated_signal` is set only by content with non-whitespace characters. |
| `pipecat/tests/test_openai_llm_function_call_deferral.py` | One test: whitespace-only text does not defer a node transition. |
| `api/services/workflow/pipecat_engine.py` | A transition function called after `_call_disposed` is ignored with a warning and `run_llm=False`. |
| `api/tests/test_end_node_transition.py` | Two tests. |
| `api/shuwa_version.py` | `shuwa-0.0.8`. |

## Notes

- The deferral is dograh's own code carried in the pipecat fork (`is_node_transition` registry marker), so the fix is a fork change on the `shuwa/minimax-japanese` branch, not an upstream-Pipecat patch to rebase. The pipecat commit must be pushed to `deepera/pipecat` before the dograh-shuwa commit that pins it.
- Deliberately not done: a fallback timer for deferred transitions, interruption handling, and suppressing the end node's completion. The last would have silenced the farewell of every workflow whose end node speaks it (workflows 1–10 and 13 here); the disposed-call guard covers the double goodbye without touching what an end node may say.
- The image bakes pipecat from the submodule working tree, so the fix was deployed from the dirty tree before the commit (`-dirty` build provenance on `/health` until rebuilt from the commit).
- Five test calls after the first deploy (runs 594–598): no deferral loss; the double goodbye in two of them led to the guard. Agent-side follow-ups noted for aicall-admin: after a confirmed abort the agent waits a turn before End call (run 598); a failure line was spoken without a failed tool call (run 597).
