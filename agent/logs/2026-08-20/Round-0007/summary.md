# Round 0007 Summary

## Description

ElevenLabs v3 models work on this deployment. The blocker was never the model or the key: **v3 is not served on the realtime TTS WebSocket** that dograh uses, and that was dograh's only ElevenLabs transport. The fix chooses the transport from the model name — `eleven_v3*` over HTTP streaming, everything else unchanged — and `stability` becomes a per-workflow setting instead of a hard-coded 0.8.

## Work done

- **`api/services/pipecat/elevenlabs_tts.py`** (new) — `ElevenLabsOwnedSessionHttpTTSService`: owns its `aiohttp` session (as `minimax_tts.py` does), and **never sends `previous_text`**, which v3 rejects outright.
- **`api/services/pipecat/service_factory.py`** — `_is_elevenlabs_v3_model()` and the transport branch. `base_url` keeps its `https` scheme and loses any trailing slash; `sample_rate` is deliberately not passed, so the phone path stays 8 kHz; the session carries a 30 s timeout.
- **`api/services/configuration/registry.py`** — `stability` (default 1.0, bounded 0–1), sent by **both** transports; the model field offers five models instead of one.
- **`api/tests/test_elevenlabs_v3_transport.py`** (new) — 21 tests: routing, URL handling, settings, the `stability` default, the `previous_text` payload, session cleanup, and output format from the transport's sample rate.
- **Documents** — findings, plan (revised against the review) and the review report, plus `live-check.py` beside the plan.
- **Deployed**, and workflow 13's model name corrected.

## Verification

The measurements that decided the design are in `agent/plans/2026-08-20/Round-0007/00-findings-elevenlabs-v3.md`. What proves the implementation:

```
live      ours    20.16s audio, 18 frames, 0 errors   (4-sentence turn, workflow 13's own config)
          control  4.48s audio,  6 frames, 2 errors   (pipecat unpatched, same key and model)
                   "unsupported_model … previous_text or next_text is not yet supported"
suite     2033 passed / 32 failed, against a 2012 / 32 baseline — same failure list, +21 tests
deployed  ElevenLabsOwnedSessionHttpTTSService, stability 1.0, https base_url
          — checked inside the running container against the stored configuration
migrate   b3d7c1a95e42 → d4b83a1f6c27 → 8295ed5886f9; telephony_trunks created
```

The **control** is the point of the live check. Without it, "our code produced audio" says nothing about a defect that only appears from the second sentence onward.

## The defect a single-utterance test cannot see

Pipecat's HTTP service sends `previous_text` on every request after the first *within a turn*, suppressing it only for models in an exact-match set holding the single string `"eleven_v3"`. `eleven_v3_conversational` is not in it, and the API answers **400 `unsupported_model`**. Since the resulting `ErrorFrame` is non-fatal, the agent would have spoken the first sentence of every turn and silently truncated the rest — on a live order-taking line, while appearing to work.

Found by the plan review, not by the implementation, and confirmed against the live API before acting on it. The irony worth remembering: bare `eleven_v3` **is** in pipecat's set, so testing with that model would have shown a clean pass and shipped the bug on the one model this round was for.

## Notes for later

- **Workflow 13's v5 is still a draft.** Live calls use the published v4, which is MiniMax. Publishing is what switches the line to v3 — deliberately left to the user, since it changes what callers hear.
- **Report the prefix bug upstream.** Pipecat's `ELEVENLABS_CONTEXT_UNSUPPORTED_MODELS` should be a prefix test, not an exact-match set; every future `eleven_v3_*` hits this. Our subclass makes the fork correct meanwhile, with no carried patch.
- **`/health` reports `turn_enabled: false`** although `AGENTS.md` documents TURN as enabled and `coturn` runs. `ENABLE_COTURN` is set nowhere in `deploy/shuwa`, and the code deriving it is byte-identical before and after the Round 0006 rebase and untouched by all 29 upstream commits — so this predates this round. Effect: browsers are told not to request relay credentials while coturn sits idle. Worth a look on its own.
- **v3 costs ~+0.35 s to first audio per turn**, measured on both transports. The rollback if that proves too slow is a settings change, not a deploy.
- **Barge-in on the HTTP path aborts the socket rather than telling ElevenLabs to stop generating**, unlike the WebSocket path's `close_context`, so an interrupted long sentence may still be billed in full.
- **No retry on the HTTP path**: a transient 429 or 5xx skips that sentence and the call carries on.
- **Usage metrics key on the service class name**, so workflow 13's rows move to `ElevenLabsOwnedSessionHttpTTSService#0` and per-processor cost reporting will show a discontinuity.
- **Two API keys were echoed in cleartext into the working session** while inspecting workflow 13's configuration — the OpenAI key and the Azure STT key on that workflow. They should be rotated alongside the MiniMax key already outstanding from Round 0003.
