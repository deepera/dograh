# Round 0011 Summary

## Description

A quiet caller is prompted `user_idle_max_prompts` times before the silence after the last prompt ends the call. The default stays at upstream's 1; workflow 16 is set to 2 on its Settings page, so with its 10 s idle timeout a caller has about 30 s of silence before being hung up on, and hears the agent's "cannot hear you" twice first.

## Changes

| File | Change |
|---|---|
| `api/schemas/workflow_configurations.py` | `DEFAULT_USER_IDLE_MAX_PROMPTS = 1`, `MAX_USER_IDLE_MAX_PROMPTS = 5`; field `user_idle_max_prompts` (1–5). |
| `api/services/workflow/pipecat_engine_callbacks.py` | `UserIdleHandler(engine, max_prompts=1)`: prompt while `retry_count <= max_prompts`, then the disconnect message and `end_call_with_reason`. `create_user_idle_handler(engine, max_prompts=…)`. |
| `api/services/workflow/pipecat_engine.py` | `set_user_idle_max_prompts()`; `create_user_idle_handler` passes it. |
| `api/services/pipecat/run_pipeline.py` | Reads the setting next to `end_call_delay_secs`. |
| `ui/src/app/workflow/[workflowId]/settings/page.tsx`, `ui/src/types/workflow-configurations.ts`, `ui/src/client/types.gen.ts`, `…/ConfigurationsDialog.tsx` | "User Idle Prompts Before Hangup" on the Settings page (state, dirty check, payload); fallback 2 and resolver; generated type by hand; the dialog forwards the resolved value so it never drops the key. |
| `api/tests/test_user_idle_prompts.py` | Four tests. |
| `api/shuwa_version.py` | `shuwa-0.0.7`. |

## Notes

- The wording of each prompt is the agent's: the handler appends the same English instruction each time, and agent 16's prompt makes it say why it repeats (「恐れ入ります、お声が聞こえませんでした。…」) and, on the disconnect instruction, that the line seems dead before the goodbye.
- The default (1) is upstream's behaviour, so no other workflow changes; workflow 16 carries 2 in its configuration (row and definitions 100/101).
- Runs read `workflow_run.definition.workflow_configurations`, so a changed value reaches phone calls on the next publish; the default needs no publish.
