# Round 0011: How many times a quiet caller is prompted

## User Prompts

*(Given while working in aicall-admin, Round 0062; recorded here because the change lives in this repository.)*

### Two repeats, then the goodbye

I made a test call. It looks good. Let's allow two repeats of the same question and the third noce says the line seems dead before the goodbye.

## Assistant summary

Upstream's `UserIdleHandler` prompts a quiet caller once ("are you still there?") and ends the call at the second silence. The count is now a workflow setting, `user_idle_max_prompts` (default **1** = upstream's behaviour, 1–5; workflow 16 set to 2): the first N idle events append the prompt instruction, the next appends the disconnect instruction and calls `end_call_with_reason`. Wired like the end-call delay — schema field, `run_pipeline.py` → `engine.set_user_idle_max_prompts()`, `create_user_idle_handler(max_prompts=…)` — with a Settings-page field "User Idle Prompts Before Hangup" (types, generated client type by hand, the unused dialog kept level). Tests: `api/tests/test_user_idle_prompts.py` (two prompts then hang-up, upstream's one-prompt behaviour, reset on activity, schema default and bounds); with the existing idle/realtime, end-call-delay and schema tests, 46 pass in the throwaway api container. `SHUWA_VERSION` → `shuwa-0.0.7`. Deployed with `make build`.
