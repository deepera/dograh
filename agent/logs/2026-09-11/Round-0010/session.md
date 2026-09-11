# Round 0010: A pause before hanging up

## User Prompts

*(All given while working in aicall-admin, Round 0061; recorded here because the change lives in this repository.)*

### Five seconds of silence before the line is cut

I made a test call to agent 16, check what happened. I have given both locations in one reply but the voice agent seems not remember the dropoff location. Besides, we should add a 5 seconds waiting before cutting off the line which makes it more polite.

### Why the runtime, not the agent

Why you need to update dograh-shuwa?

### The setting was not on the Settings page

I cannot find the place to change the setting of end_call_delay_secs.

### Keep this repository's record complete

The change of dograh-shuwa should be summerized in its own round files.

## Assistant summary

**Why here.** The moment of hang-up is the runtime's: when the agent enters the end node, `end_call_with_reason` queues the `EndFrame` right behind the farewell audio, and nothing in a workflow definition can put a gap there — transition speech carries words, not silence; the end node has no delay setting; the LLM never sees the hang-up. So the pause is a runtime feature with a per-workflow setting.

**What changed.** `end_call_delay_secs` (default **5**, 0–30) on `WorkflowConfigurationDefaults`; `run_pipeline.py` hands it to the engine (`set_end_call_delay_secs`); in `end_call_with_reason` the graceful path queues that many seconds of PCM-16 silence as an `OutputAudioRawFrame` on the task ahead of the `EndFrame`. The silence travels the pipeline behind whatever the agent is still saying and the transport plays it at real-time pace, so the call ends exactly that long after the last word — a timer started when the end is decided would run *during* the farewell (still being synthesised) and add nothing. Aborts (`CancelFrame`) and text chat (no audio configuration) are unchanged. Tests in `api/tests/test_end_call_delay.py`; 40 pass with the schema tests, run in a throwaway `shuwa/dograh-api` container (the image ships no pytest: `pip install --target`). `SHUWA_VERSION` → `shuwa-0.0.6`.

**UI, twice.** The field first went into `ConfigurationsDialog.tsx`, which turned out to be unused — the live workflow **Settings** page (`settings/page.tsx`) has its own form, and that is where the user looked and did not find it. Added there beside "Max User Idle Timeout" (state, dirty check, save payload, input). The first ui build failed on the resolver in `types/workflow-configurations.ts`: the generated `WorkflowConfigurationDefaults` (from `client/types.gen.ts`) did not have the key, so `defaults?.end_call_delay_secs` typed as `{}`; the key was added to `types.gen.ts` by hand, in the form `npm run generate-client` would produce.

**Deployed** to `deploy/shuwa`: api (`make build` built it before the ui failure), ui rebuilt twice with `make build-ui`; `/health` reports `shuwa-0.0.6`, ARI reconnected, the Settings page carries the field. Committed later with Round 0061 of aicall-admin.
