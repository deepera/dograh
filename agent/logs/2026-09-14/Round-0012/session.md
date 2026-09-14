# Round 0012: A node transition deferred behind speech that never comes

## User Prompts

### Fix the swallowed transition call

*(Context, from the aicall-admin session: in phone run 592 on workflow 16 the caller's first 「はい」 after 「行き先は熊本空港でよろしいでしょうか」 produced a completion with no speech and no function-call event, then eight seconds of silence until the caller repeated はい, after which Move to Search ran normally. The assistant's reading: pipecat defers a node-transition call until the bot stops speaking whenever the same completion carried any text, and clears the pending call when the next completion starts; text that is never voiced — whitespace only — leaves the call pending until it is discarded.)*

Start a new round in dograh-shuwa to fix the swallowed transition call

### Test calls on the fix

I have made several new calls for testing. Check this calls and see if any more improvements can be made in this round.

## Assistant Summary

**Where the bug is.** The deferral lives in the pipecat fork (`pipecat/src/pipecat/services/openai/base_llm.py`, dograh's node-transition code, not upstream Pipecat's): a completion that produced *any* text and a node-transition call parks the call in `_pending_node_transition_function_calls` until a `BotStoppedSpeakingFrame` arrives, and the next completion silently empties that list. `tts_service.py` drops whitespace-only text before synthesis (`text.lstrip("\n")`, then `if not text.strip(): return`), so a completion of 「\n」 + `move_to_search` speaks nothing, nothing stops, and the call waits until the caller's next words discard it. Run 592's event log matches: a completion at 00:58:29 with no bot text and no function-call event, then `move_to_search` at 00:58:37 on the caller's repeat.

**Fix (pipecat fork, `base_llm.py`).** Two layers:
1. Only text that can become speech counts as generated text (`_counts_as_speech`: non-whitespace), so whitespace + transition runs the transition at once, as a bare transition does.
2. A fallback for every other way speech can fail to start (text filtered away, TTS failure): after a response that deferred a transition, `_arm_node_transition_fallback()` starts a task that waits `NODE_TRANSITION_TTS_GRACE_SECS` (5 s; speech normally starts under a second) and, if no `BotStartedSpeakingFrame` has arrived, logs a warning and runs the pending calls. `BotStartedSpeakingFrame` stands the fallback down (the `BotStoppedSpeakingFrame` path runs the calls as before); `InterruptionFrame` and a new completion discard pending calls, now with a warning naming them instead of silently.

**Tests (`pipecat/tests/test_openai_llm_function_call_deferral.py`, +4):** whitespace is not speech; the fallback runs the deferred transition when no speech started; it stands down when speech has started; a new completion discards audibly. With `test_llm_service.py`: 73 pass (run in a throwaway `shuwa/dograh-api` container with `PYTHONPATH=/work/src`). Version `shuwa-0.0.8`. API image rebuilt from the working tree (pipecat is installed from the submodule tree, so the patch ships without a pipecat commit; the commit and pin bump come with the round's commit) and recreated.

### Assistant Summary (the five test calls, runs 594–598)

**The fix held.** 87 completions, no stall, no fallback warning and no discard warning in the api log — no whitespace-only deferral occurred in these calls, and every transition ran as intended (updates, cancel, farewell, goodbye).

**A regression it uncovered: the double goodbye (runs 594, 597).** After 「Move to Farewell」 the engine still runs one more completion in the end node; the end node has no edges, but the global end-call function stays registered, so the model called it and its transition speech (「またのご利用をお待ちしております。失礼いたします。」) played over the farewell. Runs 591 and 592 show the same completion without the second call: before this round that call was deferred behind unvoiced text and lost — the bug being fixed was hiding this one. Fix in `api/services/workflow/pipecat_engine.py`: a transition into an end node answers `run_llm=False` (the hang-up still comes from `on_context_updated`, which the aggregator runs regardless), and a transition function called once the call is disposed is ignored with a warning. Tests `api/tests/test_end_node_transition.py` (3); with the Round 0010/0011 suites, 12 pass. API image rebuilt and recreated; text-chat run 599 (booking through the farewell): `move_to_farewell`, the farewell speech, session end — and no `end_call` after it.

**Not this round (agent 16, aicall-admin):** run 598 — after a confirmed abort the agent said 「うけたまわりました。」 and waited for a next turn to call End call, so the caller hung up on silence; with the deferral now reliable the prompt can say the word and call End call in the same output. Run 597 — the model announced 「ご予約の登録ができませんでした」 without any tool call; a rule that failure wording follows only an actual failed call is due. Run 594 — a refusal for the destination and a confirmation for the pickup were spoken in one breath.

Also noted, unchanged: pipecat's "heartbeat frame not received" warnings appear at the same rate as before this round (2–3 per call).

### Is all of this necessary?

Do you think all your fixing in this round to the dograh code is necessary? I feel like you introduce new issues when you solve existing issues and then you add more code to address the introduced issues. Check your implementation again to see if we actually do not need to change the code.

## Assistant Summary (re-check: the round reduced to two small changes)

**Verdict: two lines of cause, one small guard, and everything else was unnecessary — one piece of it harmful.**

- **The cause (kept, 3 lines, pipecat fork `base_llm.py`).** Whitespace-only text from the model no longer counts as generated text, so it no longer defers a node transition behind speech that TTS will never produce. That is the whole mechanism of run 592, and there is no configuration or prompt that prevents a model from emitting a newline before a tool call. One test.
- **The stray end-call (kept, 10 lines, `pipecat_engine.py`).** A transition function called after the call has been disposed is ignored with a warning. The end node keeps the previous node's functions callable, so the completion run there let the model call the end-call transition and replay its speech over the farewell (runs 594, 597); the old deferral hid it by losing that call. Two tests.
- **Removed: the fallback task, the `BotStartedSpeakingFrame` and `InterruptionFrame` handling, the discard warnings** — insurance against failure modes never observed (TTS dropping non-blank text, TTS failing), at the cost of a timer, three frame handlers and new state in the LLM service.
- **Removed, and it would have been a regression: `run_llm=False` on the transition into an end node.** Agent 16's end node says nothing, but the end nodes of workflows 1–10 and 13 *are* the farewell — 「この発話のあと、システムが自動で通話を切断する」 — and that change would have silenced every one of them. The disposed-call guard covers the double goodbye without touching what an end node may say.

Tests: pipecat deferral + LLM service 70 pass (ruff clean); api 11 pass. Version stays `shuwa-0.0.8`. Image rebuilt from the reduced tree and recreated.

### Commit

Commit the round and give me the push commands. We should push the tags as well.
