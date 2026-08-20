# Review — implementation plan for ElevenLabs v3 support

Reviews `agent/plans/2026-08-20/Round-0007/01-implementation-elevenlabs-v3.md` (the plan) against the code it touches, with `00-findings-elevenlabs-v3.md` read only for the claims the plan rests on. Everything below was checked in the working tree; file:line references are to this checkout (`pipecat` at `c6cffed02`, branch `shuwa/minimax-japanese`).

The diagnosis is right and the shape of the fix — choose the transport from the model name, no new protocol, no pipecat patch — is the right shape. The plan is also unusually careful about two traps that would otherwise be found the hard way (the `wss://` normalization and the `sample_rate` pin), and both warnings are factually correct. But the plan is built on one live test of a *single* utterance, and the failure that matters most on this path only appears from the **second sentence of a turn onwards**. That failure is already documented in the pipecat submodule sitting in this repo, and the guard upstream wrote for it does not cover the model the plan selects.

## 1. Claims verified against the code

| Plan / findings claim | Verdict | Evidence |
|---|---|---|
| The `ELEVENLABS` branch passes `text_filters`, `skip_aggregator_types`, `silence_time_s=1.0`, `reconnect_on_error=False`, and normalizes the URL to `wss://` | Confirmed | `api/services/pipecat/service_factory.py:624-649`; `_elevenlabs_websocket_url` at `:196-212` |
| `ElevenLabsHttpTTSService.__init__` accepts `text_filters`, `skip_aggregator_types`, `silence_time_s` | **Confirmed — the worry is unfounded.** They are not on the subclass, but its `__init__` ends with `**kwargs` forwarded to `super().__init__` (`pipecat/src/pipecat/services/elevenlabs/tts.py:1135`, `:1239-1248`), and all three are real parameters on `TTSService.__init__` (`pipecat/src/pipecat/services/tts_service.py:161`, `:173`, `:182`). No `TypeError`. | — |
| `ElevenLabsHttpTTSSettings` has `voice`, `model`, `stability`, `similarity_boost`, `speed` | Confirmed | `elevenlabs/tts.py:247-269` for the last three; `voice` and `model` come from the base `TTSSettings`/`ServiceSettings` (`pipecat/src/pipecat/services/settings.py:436-459`) |
| Omitting `sample_rate` makes the service resolve it from the `StartFrame` | Confirmed, and it is genuinely what keeps the phone path at 8 kHz | `tts_service.py:308-309` stores `_init_sample_rate`; `TTSService.start()` at `:570` does `self._sample_rate = self._init_sample_rate or frame.audio_out_sample_rate`; the HTTP service then derives `output_format` from `self.sample_rate` in its own `start()` (`elevenlabs/tts.py:1330-1332`). The transport rate comes from the telephony provider spec (`api/services/pipecat/audio_config.py:72-104`) and reaches the `StartFrame` via `pipeline_builder.py:191`. |
| `pcm_8000` is what 8 kHz maps to | Confirmed | `elevenlabs/tts.py:119-146` |
| The settings dialog renders a new numeric property with no frontend change | Confirmed (see Minor 6 for the line numbers) | `ui/src/components/ServiceConfigurationForm.tsx:530-537` enumerates every schema property except `provider`/`api_key`; `:858-870` renders `type: number` as `<Input type="number" step="any" min max>` with `setValueAs: Number`, which is exactly how `speed` renders today |
| `examples` is what turns the model field into a menu | Confirmed | `ServiceConfigurationForm.tsx:140` — `schema.enum || schema.examples`; `ELEVENLABS_TTS_MODELS` is wired as `examples` at `api/services/configuration/registry.py:1031-1038` |
| MiniMax is the session-ownership precedent | Confirmed, and the citation is exact | `api/services/pipecat/minimax_tts.py:13-23`; session created at `service_factory.py:831` |
| `speed` is the precedent for a bounded numeric on this config | Confirmed | `registry.py:1030` — `speed: float = Field(default=1.0, ge=0.1, le=2.0, ...)` |
| `_validate_elevenlabs_api_key` is `return True` | Confirmed | `api/services/configuration/check_validity.py:401-402` |
| A bad model name yields a readable `ErrorFrame` on the HTTP path | Confirmed | `elevenlabs/tts.py:1478-1481` |
| Only workflow 13 uses ElevenLabs | Not re-checked (read-only review, no DB access). Taken as measured. | — |

One more thing the plan does not claim but should, because it is the strongest argument in its favour: **dograh already runs HTTP TTS on live phone calls.** Every other workflow in this deployment is MiniMax, which is `MiniMaxHttpTTSService` over a per-service `aiohttp` session (`service_factory.py:803-846`). So "HTTP TTS in the phone pipeline" is not a new risk class here; it is the status quo for most of the fleet.

## 2. Strengths

The `base_url` warning is correct and non-obvious: `_elevenlabs_websocket_url()` rewrites `https` → `wss` (`service_factory.py:196-212`) while the HTTP service interpolates its `base_url` straight into `f"{self._base_url}/v1/text-to-speech/..."` (`elevenlabs/tts.py:1426`). Passing the normalized URL would produce `wss://.../v1/...` into `aiohttp` and fail in a way that looks nothing like its cause.

The `sample_rate` warning is likewise correct and is the kind of thing that would have silently degraded the phone path to 24 kHz-resampled audio rather than failing.

Choosing the transport from the model name — rather than adding a user-visible "transport" setting — is the right call: it makes rollback a single settings change (§6 is accurate), and it keeps the fast WebSocket path for the models that support it.

Deployment order in §5 is correct: image first, configuration second. The reverse order would put agent 13 back into the 403 for the length of the build.

Declining Text-to-Dialogue is well argued, and §5 of the findings has the measurements to back it (the 40-character buffer and the 20 s keep-alive really are disqualifying for a phone call).

## 3. Issues

### Critical

**C1. `eleven_v3_conversational` will speak only the first sentence of every multi-sentence turn.** `ElevenLabsHttpTTSService.run_tts` sends `previous_text` on every request after the first one in a turn, suppressing it only for models in `ELEVENLABS_CONTEXT_UNSUPPORTED_MODELS` — and that set is an **exact-match membership test containing the single string `"eleven_v3"`** (`pipecat/src/pipecat/services/elevenlabs/tts.py:63-66`, used at `:1435-1436`). `eleven_v3_conversational` is not in it. Upstream's own changelog describes precisely what then happens: *"Fixed `ElevenLabsHttpTTSService` sending `previous_text` with the `eleven_v3` model, which rejects that parameter. ElevenLabs returned a 400 error for every request after the first sentence of a turn, so only the first sentence of a multi-sentence response was spoken."* (`pipecat/CHANGELOG.md:1604-1608`, PR #4925; regression test at `pipecat/tests/test_elevenlabs_tts.py:397-399`). `_previous_text` is only cleared on `TTSStoppedFrame`, `InterruptionFrame` or `LLMFullResponseEndFrame` (`elevenlabs/tts.py:1334-1347`), so it persists across the sentences *inside* one bot turn — exactly the case that matters. The resulting `ErrorFrame` is non-fatal (`api/services/pipecat/event_handlers.py:213-216`), so the call continues and the agent simply truncates itself mid-answer. The plan's live test drove "one Japanese line" (findings §1) and therefore could not see this.

The plan's model-prefix rule and pipecat's exact-match rule disagree about what "v3" means, and the disagreement lands on the one model this round is for. Note the irony that bare `eleven_v3` — the other entry the plan proposes to add to the menu — is the *safe* one.

Fix, cheapest first: (a) in the new `ElevenLabsOwnedSessionHttpTTSService`, override `run_tts` to clear `self._previous_text = ""` before delegating to `super().run_tts(...)` — three lines, keeps the parent's `@traced_tts`, and costs only cross-sentence prosody continuity, which v3 does not accept anyway; or (b) patch pipecat to make the membership test a `eleven_v3` prefix check and send that upstream, which is the real bug — but that adds a carried patch, which `AGENTS.md` advises against, and forces the pipecat-commit-before-superproject-commit dance plus a `check-src`-clean submodule before `make build-api`. I would take (a) now and file (b) upstream. Either way §4.1 needs the payload test described in M4.

### Major

**M1. Nothing verifies that v3 returns character alignment, and the whole bot-transcript path depends on it.** `ElevenLabsHttpTTSService` is constructed with `push_text_frames=False` (`elevenlabs/tts.py:1242`), so it never emits the fallback `TTSTextFrame` that non-timestamp services push after synthesis (`tts_service.py:1279-1302`). On this service the *only* source of spoken-text frames is `add_word_timestamps()` driven by the `alignment` / `normalized_alignment` payloads of `/stream/with-timestamps` (`elevenlabs/tts.py:1505-1542`), and the code degrades silently when they are absent — `if raw_alignment:` simply does nothing. If `eleven_v3_conversational` returns audio without alignment, the agent speaks but **nothing it says reaches the LLM context, the realtime transcript, or the integrations that read `TTSTextFrame`** (`api/services/pipecat/realtime_feedback_observer.py:198`, `:244`; `api/services/integrations/paygent/collector.py:679-681`), and the sequencer's spoken slot never completes (`tts_service.py:1256-1265` with `build_tracker=not self._push_text_frames`), which can hold skipped frames queued behind it. The findings' table row "HTTP streaming works" and the plan's "6 frames, 2.32 s of audio, 0 errors" both measure audio, not text. Fix: make the live check in §4.2 assert on `TTSTextFrame`s (or on `add_word_timestamps` calls), not just audio frames, and treat "no alignment" as a blocker rather than a detail — if v3 does not align, this design needs `push_text_frames` behaviour the subclass would have to supply.

**M2. The sketch drops the trailing-slash normalization along with the `wss://` rewrite.** `_elevenlabs_websocket_url()` does `parsed.path.rstrip("/")` (`service_factory.py:210`); passing `user_config.tts.base_url` raw, as §2.2 does, hands the HTTP service whatever the user typed, and it interpolates without normalizing (`elevenlabs/tts.py:1426`), giving `https://api.eu.residency.elevenlabs.io/elevenlabs//v1/text-to-speech/...`. This is not hypothetical: the existing test fixture for the Data Residency case is written with a trailing slash (`api/tests/test_elevenlabs_stt_service_factory.py:168-186`). Fix: `base_url=user_config.tts.base_url.strip().rstrip("/")`, and assert it in the test that §4.1 already promises for the `https://` side.

**M3. `stability=user_config.tts.stability` as a bare attribute access will break an existing test and any non-pydantic config path.** The file's own convention for optional fields is `getattr(user_config.tts, "speed", None)` (e.g. `service_factory.py:604`, `:651`, `:681`), and the existing ElevenLabs TTS fixture is a `SimpleNamespace` with no `stability` (`api/tests/test_elevenlabs_stt_service_factory.py:46-56`), so `test_elevenlabs_tts_uses_normalized_websocket_url` fails with `AttributeError` the moment §2.4 lands. Use `getattr(user_config.tts, "stability", 1.0)` in both branches. (Stored configurations parsed through the pydantic model will get the default, so this is mainly about fixtures and any override path that hands the factory a dict-shaped object — but the failure mode is a 500 at pipeline build, so cheap defensiveness is warranted.)

**M4. The §4.1 tests only assert which class was constructed, which is the failure mode least likely to occur.** As written they would pass with C1, M1 and M2 all present. Concretely, and all cheap:
- **Payload test** — build the HTTP service with a fake session (copy `pipecat/tests/test_elevenlabs_tts.py:366-399` verbatim; it already exists) and assert that a `eleven_v3_conversational` request with `_previous_text` set omits `previous_text`. This is the regression test for C1.
- **Alignment/text test** — drive one utterance through `pipecat.tests.utils.run_test` with a stubbed streaming response that carries alignment, and assert `TTSTextFrame`s come out; then the same without alignment, to document what happens.
- **Sample-rate test** — send `StartFrame(audio_out_sample_rate=8000)` and assert `_output_format == "pcm_8000"`. This guards the §2.2 trap directly instead of by prose.
- **Interruption test** — an `InterruptionFrame` mid-response, asserting no further `TTSAudioRawFrame` for that context.
- **Construction style** — the existing tests `patch("api.services.pipecat.service_factory.ElevenLabsTTSService")` and assert on `call_args.kwargs` (`test_elevenlabs_stt_service_factory.py:178-186`). Do the same for the HTTP class rather than asserting `isinstance` on a real instance: a real construction also builds a real `aiohttp.ClientSession()`, which wants a running event loop and otherwise leaks an unclosed session into the suite. Patching also lets the tests assert `stability`, `speed`, `voice` and `base_url` without touching the network.

### Minor

**m1. Interruption is fine, but the plan should say why, and it is not free.** I traced it: an `InterruptionFrame` reaches `FrameProcessor.process_frame` (`pipecat/src/pipecat/processors/frame_processor.py:667-668`) on the input task, and `_start_interruption()` cancels and recreates the *process* task (`:871-891`), which is where `run_tts` is being iterated (`tts_service.py:1274`) — so the in-flight `aiohttp` read is cancelled and audio stops. Nothing keeps arriving. The difference from the WebSocket service is server-side: `ElevenLabsTTSService.on_audio_context_interrupted()` sends `close_context` so ElevenLabs stops generating (`elevenlabs/tts.py:885-889`, `:860-873`); the HTTP path just aborts the socket, so a barge-in on a long sentence can still be billed for the whole sentence. On a phone line with frequent barge-in that is a real, if small, cost line. Worth one sentence in §7 rather than silence.

**m2. Error handling is strictly worse on the HTTP path and the plan presents it as strictly better.** It is more *diagnosable* (M-quality error text, findings §7 — true, `elevenlabs/tts.py:1478-1481`), but there is no retry and no reconnect: a transient 429/5xx yields a non-fatal `ErrorFrame` and that sentence is simply never spoken, with the call carrying on (`event_handlers.py:213-216`). The WebSocket path at least has a reconnect path (disabled here via `reconnect_on_error=False`, admittedly). Consider one retry on 429/5xx inside the subclass, or at minimum log at `error` so a silent-sentence complaint is greppable.

**m3. The session has no timeout and pays a TLS handshake on the first utterance.** `aiohttp.ClientSession()` defaults to a 5-minute total timeout; a hung ElevenLabs response stalls the turn for that long. And the 0.48–0.61 s figure in findings §5 is explicitly a *warm connection* number — the greeting on each call additionally pays connect+TLS on a fresh session. Consider `timeout=aiohttp.ClientTimeout(total=30, sock_connect=5)`. (MiniMax has the same two properties, so this is a fleet-wide nit, not a regression.)

**m4. Usage metrics change key.** Metrics are aggregated as `f"{processor}|||{model}"` (`api/services/pipecat/pipeline_metrics_aggregator.py:70`, `:100`), where `processor` is the service class name — today `ElevenLabsTTSService#0` (see `api/tests/test_run_usage_response.py:13`). Workflow 13's rows will move to `ElevenLabsOwnedSessionHttpTTSService#0`, so per-processor usage/cost reporting discontinuities are expected. TTFB and usage metrics themselves are at parity (`can_generate_metrics` is True and both `start_tts_usage_metrics`/`stop_ttfb_metrics` are called — `elevenlabs/tts.py:1291-1297`, `:1483`, `:1499`, `:1583`). Consider naming the subclass something that reads well in a usage table.

**m5. "Changing the default from 0.8 to 1.0 affects nothing that exists" is slightly overstated.** It does change one thing that exists: workflow 13's stored definition has no `stability`, so today it is synthesized at the hard-coded `0.8` and after the change at `1.0`. That is the intended outcome (findings §7 argues for it), but the plan should say "changes exactly one workflow, deliberately" rather than "nothing".

**m6. The `ServiceConfigurationForm.tsx` line citations point at the wrong function.** Lines 326 and 336 are inside `setServicePropertyValues`, which seeds default *values* into the form state; the rendering loop is `getConfigFields` at `:530-537` plus `renderServiceFields` at `:587`/`:603`, and the numeric input is at `:855-870`. The conclusion ("no frontend change") is right; only the evidence is misfiled. Worth fixing since the plan is a durable record.

### Nit

**n1. The model menu omits models the plan's own tests treat as supported.** §4.1 uses `eleven_turbo_v2_5` as a WebSocket-path example, but §2.3 does not add it to `ELEVENLABS_TTS_MODELS`, so it stays free text. Adding `eleven_turbo_v2_5` (and arguably `eleven_multilingual_v2`) costs nothing and is consistent with the "menu instead of typo" argument.

**n2. ElevenLabs has no `language` field in this codebase, and this round is for a Japanese agent.** `ElevenlabsTTSConfiguration` (`registry.py:1023-1046`) exposes no language, so `language_code` is never sent; and even if it were, `ELEVENLABS_MULTILINGUAL_MODELS` is `{eleven_flash_v2_5, eleven_turbo_v2_5}` (`elevenlabs/tts.py:58-61`), so pipecat would drop it for v3 with a warning (`:1450-1457`). Japanese therefore relies entirely on model auto-detection, on both transports. Pre-existing and unchanged by this plan — but it is the kind of thing that gets blamed on the transport switch when the v3 voice mispronounces something, so it is worth a line in §7.

## 4. Design considerations

**Name-prefix routing fails closed for the next model, not open.** §7 acknowledges that a WS-unsupported model under a different name "would fail exactly as today". Worth naming the alternative explicitly so the choice is recorded: pipecat has failover machinery (`ServiceSwitcherStrategyFailover`), so a runtime "403 on handshake → fall back to HTTP" is expressible. It is more machinery than this round needs, and the prefix rule plus a readable error is the right trade for now — but if ElevenLabs ships one more HTTP-only family, the prefix rule stops being cheap.

**The two v3 rules should live in one place.** After C1 there will be two model-family predicates — dograh's `_is_elevenlabs_v3_model` (prefix) and pipecat's `ELEVENLABS_CONTEXT_UNSUPPORTED_MODELS` (exact). They encode the same fact and will drift again. If the subclass suppresses `previous_text` unconditionally (fix (a)), that is structurally fine because the subclass is only ever constructed for v3 — say so in its docstring, since that invariant is what makes it correct.

**The dead-weight note in §7 is right and should be actionable.** If ElevenLabs adds v3 to the WebSocket, the branch goes away — the docstring should name the concrete check (a `multi-stream-input` handshake with `model_id=eleven_v3_conversational` returning 101 instead of 403), so a future reader can retire it in one command.

**Deployment: one ordering hazard the plan does not mention.** If C1 is fixed inside pipecat rather than in dograh, the pipecat commit must be pushed and the submodule pin bumped *before* `make build-api`, because `check-src` fails when the submodule is off the recorded commit (workspace `AGENTS.md`, *Self-built images*). Fixing it in `api/services/pipecat/elevenlabs_tts.py` avoids that entirely, which is a second reason to prefer fix (a).

## 5. Summary

| Severity | Count |
|---|---|
| Critical | 1 |
| Major | 4 |
| Minor | 6 |
| Nit | 2 |

The plan is sound in its diagnosis, its transport choice, its two flagged traps, and its rollback story; every factual claim I could check held up, including the one the review brief singled out as an untested assumption (`text_filters`/`skip_aggregator_types`/`silence_time_s` really do reach `TTSService.__init__` through `**kwargs`). What it is missing is everything that only appears past the first sentence of the first turn: `previous_text` will 400 for `eleven_v3_conversational` on sentence two, and the bot-transcript path depends on alignment data nobody has confirmed v3 returns. Both are cheap to fix and cheap to test; neither is visible to the tests §4 currently proposes.

---

## 6. Response from the plan author

The plan was revised against this report; the disposition table lives in `01-implementation-elevenlabs-v3.md` §9. Every finding was accepted. Two were re-tested against the live ElevenLabs API rather than taken on the report's word, since both changed the design.

**C1 confirmed.** The API rejects the parameter outright, which settles it beyond the changelog inference:

```
eleven_v3_conversational + previous_text → 400 validation_error / unsupported_model
    "Providing previous_text or next_text is not yet supported
     with the 'eleven_v3_conversational' model."
eleven_flash_v2_5        + previous_text → 200, 53498 bytes
```

Fixed by option (a) — `_previous_text` cleared in `ElevenLabsOwnedSessionHttpTTSService.run_tts` — for the reasons the report gives, with the upstream fix to pipecat's exact-match set filed separately rather than carried. New plan §2.5 documents the defect, and §4.1 gains the payload regression test the report specified.

**M1 discharged by measurement.** `eleven_v3_conversational` does return character alignment on `/stream/with-timestamps` — the response carries both `alignment` and `normalized_alignment` — so the `push_text_frames=False` path still produces `TTSTextFrame`s and the bot transcript, LLM context and integrations are unaffected. The report's testing recommendation was adopted regardless: §4.2 now asserts on `TTSTextFrame`s rather than audio bytes, because the failure mode it describes is silent if v3 ever stops aligning.

M2, M3 and M4 are folded into §2.2 and §4.1 as specified. m1, m2 and m4 are recorded as risks in §7; m3's session timeout is now in the §2.2 sketch. m5, m6, n1 and n2 are corrected in place — m6 in particular mattered, since the plan is a durable record and the citations pointed at default-value seeding rather than the render loop.

The observation that **dograh already runs HTTP TTS on live phone calls** via MiniMax was the most useful thing in the report that was not a defect, and is now §1 of the plan: it reframes the change from "new transport" to "the pattern most of the fleet already uses".
