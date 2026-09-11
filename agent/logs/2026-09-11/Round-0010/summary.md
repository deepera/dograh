# Round 0010 Summary

## Description

Callers were hung up on the instant the farewell ended, which reads as being cut off. A graceful end now leaves the line open, silent, for `end_call_delay_secs` (default 5 s) before the call is ended. Per workflow, settable on the workflow's Settings page.

## Changes

| File | Change |
|---|---|
| `api/schemas/workflow_configurations.py` | `DEFAULT_END_CALL_DELAY_SECS = 5.0`, `MAX_END_CALL_DELAY_SECS = 30.0`; field `end_call_delay_secs` (0–30) on `WorkflowConfigurationDefaults`. Stored configs without the key, or with an explicit null, get the default. |
| `api/services/workflow/pipecat_engine.py` | `set_end_call_delay_secs()`; in `end_call_with_reason`, before the `EndFrame` (graceful path only, and only when an audio configuration exists), queue an `OutputAudioRawFrame` of `rate × 2 × secs` zero bytes on the task. |
| `api/services/pipecat/run_pipeline.py` | Reads the setting from the run's `workflow_configurations` after `set_audio_config`. |
| `ui/src/app/workflow/[workflowId]/settings/page.tsx` | **The place to change it**: a number input "End Call Delay (seconds)" beside "Max User Idle Timeout" — state, dirty check, save payload. |
| `ui/src/types/workflow-configurations.ts`, `ui/src/client/types.gen.ts` | The field, its fallback (5) and resolver; the generated client type gained the key by hand (what `npm run generate-client` would emit), without which the ui build fails on the resolver (`Type '{}' is not assignable to type 'number'`). |
| `ui/src/app/workflow/[workflowId]/components/ConfigurationsDialog.tsx` | The same input; this dialog is not mounted anywhere at present, kept level with the page. |
| `api/tests/test_end_call_delay.py` | Five tests: frame order and length (16 kHz × 2 bytes × 5 s of zeros, then `EndFrame`), zero delay, abort (`CancelFrame` only), no audio configuration, schema default and bounds. Run in a throwaway `shuwa/dograh-api` container (`pip install --target` for pytest, the image ships without it) with the schema tests: 40 pass. |
| `api/shuwa_version.py` | `shuwa-0.0.6`. |

## Why audio, not a sleep

The end of a call is decided while the farewell is still being synthesised and played (it is an edge's transition speech queued a moment earlier). A `sleep` here would overlap that playback and delay nothing the caller can hear. A silence frame queued on the same task is ordered behind the speech by the pipeline itself and paced by the transport, which is the only clock that knows when the last word has actually been played.

## Notes

- The setting applies to every workflow: the default is the polite behaviour, and a workflow can set 0 to restore the old one.
- To change it for one workflow: the workflow's **Settings** page → Call Settings → "End Call Delay (seconds)", save. Runs read `workflow_run.definition.workflow_configurations`, so the value reaches phone calls on the next publish.
- Text chat never queues the silence (no audio configuration), so the text-chat runner's session end is unchanged.
- Deployed to `deploy/shuwa`: `make build` (api built; ui failed on the type above), then `make build-ui` twice (type fix; Settings page), containers recreated with `docker compose --profile turn up -d --no-deps --force-recreate api ui`. `/health`: `shuwa-0.0.6`.
- Running the api tests needs a container: no local venv exists in this checkout; `docker run --rm -u root -v $PWD/api:/app/api:ro -w /app -e DATABASE_URL=… -e REDIS_URL=… -e OSS_JWT_SECRET=x -e PUBLIC_BASE_URL=… --entrypoint sh shuwa/dograh-api:latest -c 'pip install -q --target /tmp/pt pytest pytest-asyncio; PYTHONPATH=/app:/tmp/pt python -m pytest api/tests/…'`.
