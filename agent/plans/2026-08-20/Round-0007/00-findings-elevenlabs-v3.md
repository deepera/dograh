# Findings — why `eleven_v3_conversational` produces no speech

Voice agent 13 answers and stays mute when its TTS model is set to ElevenLabs v3. The model is not at fault and neither is the API key: **v3 models are not served on the realtime TTS WebSocket that dograh uses**, and that is the only transport dograh has for ElevenLabs.

Everything below was measured against the live ElevenLabs API with agent 13's own key and voice (`aRRpAlz9zwsfcqvwusHA`), not inferred from documentation.

## 1. Reproduction

Through dograh's own code path — `create_tts_service()` built from workflow 13's stored configuration, driven with one Japanese line through pipecat's test harness:

| Model | Result |
|---|---|
| `eleven_flash_v2_5` | `started=1 audio_frames=1 bytes=38896` — speaks |
| `eleven_v3_conversatonal` (as configured) | HTTP 403 at the WebSocket handshake, no audio |
| `eleven_v3_conversational` (correct spelling) | HTTP 403, no audio |
| `eleven_v3` | HTTP 403, no audio |

The failure is not fatal to the pipeline: pipecat logs `websocket unavailable after reconnect, skipping TTS` and carries on, which is why the symptom is a silent agent rather than a failed call.

## 2. The cause

Dograh reaches ElevenLabs through pipecat's `ElevenLabsTTSService`, which connects to `wss://api.elevenlabs.io/v1/text-to-speech/{voice_id}/multi-stream-input` (`pipecat/src/pipecat/services/elevenlabs/tts.py:788`). Probing both TTS WebSocket endpoints directly:

```
multi-stream-input   eleven_flash_v2_5          CONNECTED (101)
multi-stream-input   eleven_v3_conversational   HTTP 403 (empty body)
multi-stream-input   eleven_v3                  HTTP 403 (empty body)
stream-input         eleven_flash_v2_5          CONNECTED (101)
stream-input         eleven_v3_conversational   HTTP 403 (empty body)
```

Output format makes no difference — `pcm_8000`, `pcm_24000`, `mp3_44100_128` and `ulaw_8000` all 403. The rejection carries **no body**, which is why pipecat can only report "Unknown error occurred: server rejected WebSocket connection: HTTP 403".

ElevenLabs' realtime guide states it plainly: *"That endpoint does **not** support the `eleven_v3` model."* LiveKit's ElevenLabs plugin carries the identical bug report (livekit/agents#3904).

## 3. The model is available to this account

This matters, because a 403 could equally mean "your plan may not use this model". It does not:

| Request | Result |
|---|---|
| `POST /v1/text-to-speech/{voice}` `eleven_v3_conversational` | **200**, 15090 bytes of audio |
| same, `eleven_bogus_model_xyz` | 400 `model_not_found` |
| same, `eleven_v3_conversatonal` (the typo) | 400 `model_not_found` |

The middle row is the control: REST validates model ids, so the 200 on the third-party-supplied name is meaningful rather than a silent fallback.

The key is a **restricted** one — `GET /v1/models` returns 401 `missing the permission models_read`, and the ConvAI endpoints return 401 `missing convai_read`. It has what TTS needs and nothing else.

## 4. Two transports do carry v3

| Transport | v3 | flash |
|---|---|---|
| TTS WebSocket (`stream-input`, `multi-stream-input`) | **403** | works |
| HTTP streaming (`/stream`, `/stream/with-timestamps`) | works | works |
| Text-to-Dialogue WebSocket (`/v1/text-to-dialogue/stream-input`) | works | **403** |

The last row is the mirror image of the first, and together they are the whole story: the two model families are served by two disjoint realtime APIs. Changing the model name alone could never have worked.

`/v1/convai/conversation` was also tried and is **not** a candidate. It is the Agents socket: ElevenLabs runs the entire conversation there — their STT, their LLM, their tools — so it does not take a `TextFrame` and return audio, and adopting it would bypass dograh's workflow engine, LLM, STT, transfer tool and recordings. It also accepts every handshake and reports failure afterwards via close code 3000 (`agent_not_found`), and this key cannot list or create an agent anyway.

That the model is an Agents model explains the shape of the whole problem — the documentation for `eleven_v3_conversational` lives under `eleven-agents/` because that is where ElevenLabs expects it to be used.

## 5. Latency — the number that chooses the implementation

Time to first audio, warm connection, same voice, four short Japanese utterances (10–16 characters, the length an agent actually says):

| Transport | Model | First audio |
|---|---|---|
| HTTP streaming | `eleven_v3_conversational` | 0.48 – 0.61 s |
| Text-to-Dialogue WS | `eleven_v3_conversational` | 0.45 – 0.83 s |
| HTTP streaming | `eleven_flash_v2_5` | 0.18 – 0.22 s |

The WebSocket's connect-and-register cost (0.31 s) is excluded, being paid once per call. **The WebSocket transport is not faster than HTTP for this model.** v3 costs roughly **+0.35 s per turn** against flash, and that cost is in generation, not transport — so it is paid whichever route is taken.

Text-to-Dialogue additionally brings, all of which HTTP avoids:

- It **buffers until ~40 characters and 8 words** before emitting anything, so short replies like 「はい、承知しました。」 produce nothing without an explicit `flush` on every utterance.
- It **closes the socket after 20 seconds of silence** (`1008 policy violation`) unless the client sends `keep_alive` — and a caller pausing 20 seconds on a phone call is ordinary.
- It is a *dialogue* API keyed on speaker turns; single-speaker agent TTS is off-label use.
- Pipecat has no service for it, so it would mean a **new pipecat patch to carry** against every upstream bump — which `AGENTS.md` explicitly advises against.

## 6. Two defects, not one

**The transport** is the blocker described above.

**The saved model name is misspelled** — `eleven_v3_conversatonal`, missing an `i`, on workflow 13's **draft** (definition 90, v5); the published v4 still uses MiniMax. Nothing catches it: `check_validity._validate_elevenlabs_api_key()` is `return True`, and the model field is declared `allow_custom_input`, so any string saves. Over the WebSocket a wrong name is indistinguishable from an unsupported one — both are a bodiless 403.

## 7. Secondary observations

- **A bad model name becomes diagnosable on the HTTP path.** Pipecat's HTTP service yields `ErrorFrame(error=f"ElevenLabs API error: {error_text}")` (`tts.py:1480`), carrying the API's `model_not_found` body, where the WebSocket path can only say "HTTP 403".
- **`pcm_8000` works for v3**, so the telephony sample rate is not a constraint (`pcm_8000`, `pcm_16000` and `ulaw_8000` all return 200).
- **`stability=0.8`, which dograh hard-codes, is accepted but probably not honoured.** v3 documents three stability values (0.0 / 0.5 / 1.0). All four values tested return 200, but 0.8 and 1.0 produce byte-identical output sizes (48640) while 0.0 and 0.5 match each other (51200) — consistent with snapping to the nearest of the three rather than rejecting. Worth a deliberate choice rather than inheriting 0.8 by accident.
- **`ELEVENLABS_TTS_MODELS` lists only `eleven_flash_v2_5`** (`registry.py:1019`), so every other model reaches the field as free text.
