# Round 0007: ElevenLabs v3 support — the transport, not the model

## User Prompts

### Reproduce the failure and find the reason

In this round, we are going to add support for voice model "eleven_v3_converssational" from ElevenLabs. The default "eleven_flash_v2_5" is working. However, when I change the model name to "elevent_v3_conversatoinal", it won't work. Use voice agent id 13 to reproduce the error. I have already configured the new model. When you succesfully reproduced the error, search the web on how to migrate from the old model to the new one or refer to the official documentation at "https://elevenlabs.io/docs/eleven-agents/customization/voice/expressive-mode#eleven-v3-conversational". Do some tests on invoking the API with the new model and find out the reason. Use the same api key configured for voice agent id 13.

Assistant: Reproduced through dograh's own code path — `create_tts_service()` built from workflow 13's stored configuration — and the cause is the transport, not the model.

**HTTP 403 at the WebSocket handshake, no audio.** The correct spelling fails identically to the configured one, so the typo was not the cause; `eleven_flash_v2_5` speaks. Probing both TTS WebSocket endpoints at four output formats: flash connects, every v3 model 403s with an **empty body**, which is why pipecat can only report "Unknown error occurred".

**The model is available to this key** — REST returns 200 and audio for `eleven_v3_conversational`, and REST validates model ids (a bogus name and the typo both 400 `model_not_found`), so that 200 means something. The key is restricted: `models_read` and `convai_read` are both missing.

ElevenLabs' realtime guide says it outright: *"That endpoint does not support the `eleven_v3` model."* LiveKit carries the identical bug report.

**Two defects, not one:** the transport, and the misspelled model name sitting on the draft — which nothing catches, because the key validator is `return True` and the model field is `allow_custom_input`.

### Is the endpoint `/v1/convai/conversation`?

What is the wss endpoint used by pipecat? Is it "wss://api.elevenlabs.io/v1/convai/conversation"? If not, try this one.

Assistant: Pipecat uses `wss://api.elevenlabs.io/v1/text-to-speech/{voice_id}/multi-stream-input` (`elevenlabs/tts.py:788`). Tried `/v1/convai/conversation` anyway: it is not a candidate, for two independent reasons. It is the **Agents** socket — ElevenLabs runs the whole conversation there, so it does not take a `TextFrame` and return audio, and adopting it would bypass dograh's workflow engine, LLM, STT, transfer tool and recordings. And this key cannot reach it: `convai_read` is missing, so no agent can be listed or created. It also accepts every handshake and only reports failure afterwards, via close code 3000 `agent_not_found`.

The instinct was right about where to look, though: `eleven_v3_conversational` **is** the Agents TTS model, which is why its documentation lives under `eleven-agents/`.

### What about Text-to-Dialogue?

What about "wss://api.elevenlabs.io/v1/text-to-dialogue/stream-input"?

Assistant: Drove it end to end. It works — and it is not faster, which is the opposite of what a WebSocket-versus-HTTP comparison suggests.

Warm connection, four short Japanese utterances, time to first audio: **HTTP streaming 0.48–0.61 s, Text-to-Dialogue 0.45–0.83 s, flash 0.18–0.22 s**. v3 costs ~+0.35 s per turn either way, because the cost is in generation rather than transport.

Three things learned driving it, all of which HTTP avoids: it buffers until ~40 characters and 8 words, so short replies need an explicit `flush`; it closes the socket after 20 s of silence unless the client sends `keep_alive`, and a caller pausing that long on a phone call is ordinary; and pipecat has no service for it, so it would mean a new carried patch. Also the neat confirmation: **flash is 403 there**, exactly as v3 is 403 on the TTS endpoint — two disjoint realtime APIs.

### Write the findings and an implementation plan

Write a report about your findings up to now and then write an implementation plan. I will review the plan before we actually implementing it.

Assistant: `00-findings-elevenlabs-v3.md` and `01-implementation-elevenlabs-v3.md`. The plan chooses the transport from the model name, with `eleven_v3*` routed to pipecat's existing HTTP service. Three open questions raised, chief among them stability, since dograh hard-codes 0.8 and v3 defines only 0.0/0.5/1.0.

### Two decisions

1. Make stability value customisable on the model settings dialog (default to 1.0).
2. Apply to 13 only during the implementation and test. We will configure other voice agents on the Web UI.

Assistant: Both folded in. Checked two things rather than assuming: the settings dialog is schema-driven, so a numeric field renders with no frontend change; and exactly one definition in the whole database uses ElevenLabs, so a new default costs nothing elsewhere.

### Review the plan

Start a new subagent to review the plan and write the corresponding review report.

Assistant: An independent reviewer rather than a fork, so it would not inherit my reasoning. Report at `agent/reviews/2026-08-20/260820-044702-elevenlabs-v3-plan-review.md` — **1 Critical, 4 Major, 6 Minor, 2 Nit**.

The Critical is real, and I confirmed it against the live API rather than the changelog: `previous_text` accompanying `eleven_v3_conversational` returns **400 `unsupported_model`**. Pipecat sends that parameter from the second request of a turn onward, suppressing it only for the exact string `"eleven_v3"` — so the agent would speak the first sentence of each turn and silently truncate the rest. A single-utterance test cannot see it.

One Major I discharged by measurement: v3 does return character alignment, so the bot transcript is not affected. The rest — a dropped `rstrip("/")`, a bare `stability` access that breaks an existing fixture, and tests that only assert which class was constructed — were all correct.

### Update, implement, deploy

Update the plan. → Implement the plan. → Deploy it and fix the model name.

Assistant: Plan revised (§9 records the disposition of every finding), then implemented, then deployed.

Implementation is four files. The live check is what proves it, run against workflow 13's own configuration with a four-sentence turn and pipecat's unpatched class beside it as a control: **ours 20.16 s of audio and 0 errors; the control 4.48 s and 2 errors**, both the `previous_text` 400. Full suite 2033 passed / 32 failed against a baseline of 2012 / 32 — no regressions.

I introduced and caught one bug on the way: my first `run_tts` override had the wrong signature (the parent takes `(text, context_id)`), which pipecat's own test file revealed. It would have failed on the first v3 utterance.

Deployed: image rebuilt, `api` recreated, and the Round 0006 migrations applied to the live database exactly as designed — `d4b83a1f6c27` then the merge, `telephony_trunks` now present. The model name was corrected on definition 90.

**Definition 90 is still a draft**, so live calls continue to use the published v4 (MiniMax) until it is published — left deliberately, since publishing switches a live order-taking line to a new voice.
