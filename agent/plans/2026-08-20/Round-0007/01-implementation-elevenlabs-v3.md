# Implementation plan — ElevenLabs v3 support

Implements `00-findings-elevenlabs-v3.md`. That document holds the diagnosis and the measurements; this one is the change set, the order, and the checks.

**Revised** after `agent/reviews/2026-08-20/260820-044702-elevenlabs-v3-plan-review.md`. The review found one Critical defect that the original plan's single-utterance test could not see (§2.5), and its Major findings changed §2.2, §2.4 and §4 substantially. Section 9 records what was verified in response.

**The shape of the fix:** dograh keeps the WebSocket transport for the models that support it and uses HTTP streaming for the models that do not, choosing between them from the model name. No pipecat patch, no new protocol implementation, no configuration for the user to get wrong.

## 1. What is already verified

Everything this plan depends on was checked against the live API with agent 13's key and voice, or against the code in this checkout.

| Assumption | Result |
|---|---|
| Pipecat's `ElevenLabsHttpTTSService` can speak `eleven_v3_conversational` | 6 frames, 2.32 s of audio, 0 errors — through the same harness as the reproduction |
| It still speaks `eleven_flash_v2_5` | 6 frames, 1.72 s of audio |
| The phone sample rate is supported | `pcm_8000` → 200; `output_format_from_sample_rate(8000)` → `pcm_8000` (`pipecat .../elevenlabs/tts.py:119-146`) |
| Omitting `sample_rate` resolves it from the `StartFrame` | `tts_service.py:570` — `self._sample_rate = self._init_sample_rate or frame.audio_out_sample_rate`; the HTTP service derives `output_format` from it in its own `start()` (`elevenlabs/tts.py:1330-1332`) |
| `text_filters`, `skip_aggregator_types`, `silence_time_s` are accepted by the HTTP service | Yes — via `**kwargs` to `TTSService.__init__` (`elevenlabs/tts.py:1135`, `:1239-1248`; `tts_service.py:161`, `:173`, `:182`). No `TypeError` |
| `ElevenLabsHttpTTSSettings` carries `voice`, `model`, `stability`, `similarity_boost`, `speed` | `elevenlabs/tts.py:247-269` plus the base `TTSSettings` |
| Dograh has a precedent for an HTTP TTS service needing an `aiohttp` session | `MiniMaxOwnedSessionTTSService` (`api/services/pipecat/minimax_tts.py:13-23`), created at `service_factory.py:831` |
| Bad model names become readable errors on this path | `ErrorFrame("ElevenLabs API error: …model_not_found…")` (`elevenlabs/tts.py:1478-1481`) |
| **v3 returns character alignment** — the bot transcript depends on it | `alignment` and `normalized_alignment` both present on `/stream/with-timestamps` for `eleven_v3_conversational`. Measured in response to the review; see §9 |
| The cost of v3 | +0.35 s to first audio per turn, unavoidable and transport-independent |

**HTTP TTS on live phone calls is not a new risk class here.** Every other workflow in this deployment already runs MiniMax through `MiniMaxHttpTTSService` over a per-service `aiohttp` session (`service_factory.py:803-846`). This change moves one workflow onto a pattern the rest of the fleet has been using in production.

## 2. Changes

### 2.1 `api/services/pipecat/elevenlabs_tts.py` — new, session ownership and `previous_text` suppression

A subclass of `ElevenLabsHttpTTSService` that does two things, both required:

```python
class ElevenLabsOwnedSessionHttpTTSService(ElevenLabsHttpTTSService):
    """ElevenLabs HTTP TTS that owns its aiohttp session and never sends previous_text.

    Constructed only for eleven_v3* models (see _is_elevenlabs_v3_model), which reject
    previous_text/next_text with a 400 — see §2.5. That invariant is what makes the
    unconditional suppression below correct.

    Retire this class if ElevenLabs serves v3 on the realtime TTS WebSocket. The check:
    a `multi-stream-input` handshake with model_id=eleven_v3_conversational returning
    101 instead of 403.
    """

    def __init__(self, *args, aiohttp_session: aiohttp.ClientSession, **kwargs):
        super().__init__(*args, aiohttp_session=aiohttp_session, **kwargs)
        self._owned_session = aiohttp_session

    async def run_tts(self, text: str):
        self._previous_text = ""          # §2.5 — the parent would otherwise send it
        async for frame in super().run_tts(text):
            yield frame

    async def cleanup(self):
        await super().cleanup()
        if not self._owned_session.closed:
            await self._owned_session.close()
```

Session ownership mirrors `minimax_tts.py` — same problem, same shape. Without it we leak a socket and file descriptor per service instance, which means per call. Delegating to `super().run_tts()` rather than reimplementing keeps the parent's `@traced_tts` instrumentation.

### 2.2 `api/services/pipecat/service_factory.py` — choose the transport

In the existing `ServiceProviders.ELEVENLABS` branch of `create_tts_service()`, keep everything already there (the `"Name - voice_id"` back-compatibility split, `_validate_runtime_service_url`, the text filters, `skip_aggregator_types`, `silence_time_s=1.0`) and branch on the model:

```python
if _is_elevenlabs_v3_model(user_config.tts.model):
    session = aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=30, sock_connect=5),   # m3
    )
    return ElevenLabsOwnedSessionHttpTTSService(
        api_key=user_config.tts.api_key,
        aiohttp_session=session,
        base_url=user_config.tts.base_url.strip().rstrip("/"),     # M2 — https, not wss
        settings=ElevenLabsHttpTTSSettings(
            voice=voice_id,
            model=user_config.tts.model,
            stability=getattr(user_config.tts, "stability", 1.0),  # M3
            similarity_boost=0.75,
            speed=user_config.tts.speed,
        ),
        text_filters=[xml_function_tag_filter],
        skip_aggregator_types=["recording_router", "recording"],
        silence_time_s=1.0,
    )
```

with

```python
def _is_elevenlabs_v3_model(model: str) -> bool:
    """v3 models are not served on the realtime TTS WebSocket; they need HTTP streaming."""
    return (model or "").strip().lower().startswith("eleven_v3")
```

Four details that are easy to get wrong, each of which would pass review and fail quietly:

- **`base_url` must stay `https://` and must lose its trailing slash.** `_elevenlabs_websocket_url()` rewrites the scheme to `wss://` *and* does `parsed.path.rstrip("/")` (`service_factory.py:196-212`); the HTTP service interpolates its `base_url` raw (`elevenlabs/tts.py:1426`). Passing the normalized URL breaks Data Residency; passing the raw one yields `…elevenlabs.io//v1/text-to-speech/…` for any user who typed a trailing slash — and the existing Data Residency fixture does exactly that (`api/tests/test_elevenlabs_stt_service_factory.py:168-186`).
- **`stability` via `getattr`, not attribute access.** The file's convention for optional fields is `getattr(user_config.tts, "speed", None)` (`service_factory.py:604`, `:651`, `:681`), and the existing ElevenLabs fixture is a `SimpleNamespace` without `stability` (`test_elevenlabs_stt_service_factory.py:46-56`), so a bare access raises `AttributeError` at pipeline build — a 500, not a warning.
- **Do not pass `sample_rate`.** The WebSocket branch does not, and pipecat resolves it from the `StartFrame`, which is what makes the phone path 8 kHz and the web path 16 kHz. Passing `audio_config.transport_out_sample_rate` would look equivalent and would pin it.
- **Give the session a timeout.** A bare `aiohttp.ClientSession()` defaults to a five-minute total timeout, so a hung response stalls the turn for that long.

`eleven_v3` prefix matching rather than an explicit list, so `eleven_v3_conversational`, `eleven_v3` and any future `eleven_v3_*` route correctly without another change here.

### 2.3 `api/services/configuration/registry.py` — offer the models

`ELEVENLABS_TTS_MODELS` becomes `["eleven_flash_v2_5", "eleven_turbo_v2_5", "eleven_multilingual_v2", "eleven_v3_conversational", "eleven_v3"]`, so the UI lists them instead of requiring free text. `allow_custom_input` stays true — it is what lets a user reach a model we have not heard of, and removing it would trade one silent failure for another.

This is also the cheapest guard against the typo that started this: the value becomes a menu choice.

### 2.4 `stability` becomes a per-workflow setting, default 1.0

Decided: expose it rather than choose it for everyone. `ElevenlabsTTSConfiguration` gains a field beside `speed`, which is the existing precedent for a bounded numeric (`registry.py:1030`):

```python
stability: float = Field(
    default=1.0,
    ge=0.0,
    le=1.0,
    description=(
        "Voice stability. Eleven v3 models honour three values — "
        "0.0 Creative, 0.5 Natural, 1.0 Robust — and snap to the nearest; "
        "other models accept the full range."
    ),
)
```

Both branches then send it, **replacing the hard-coded `0.8`** in the WebSocket branch. One value, one place, whichever transport runs.

**The settings dialog needs no frontend change.** `ServiceConfigurationForm.tsx` enumerates every schema property except `provider`/`api_key` in `getConfigFields` (`:530-537`), renders them via `renderServiceFields` (`:587`, `:603`), and already renders `type: number` as a numeric input with `min`/`max` and `setValueAs: Number` (`:855-870`) — which is exactly how `speed` appears today. Confirm it renders after the change rather than assuming; that is cheap and it is the one part of this plan with no automated test behind it.

**The default change moves exactly one workflow, deliberately.** Checked against the live database: exactly one definition in the whole system uses ElevenLabs — workflow 13's draft (def 90) — and its `stability` is unset, so it is synthesized at the hard-coded `0.8` today and at `1.0` after this change. That is the intended outcome, not a side effect. Every other workflow is MiniMax or Azure and is untouched.

### 2.5 `previous_text` must never be sent for v3 — the defect the first draft missed

`ElevenLabsHttpTTSService.run_tts` sends `previous_text` on every request after the first **within a turn**, suppressing it only for models in `ELEVENLABS_CONTEXT_UNSUPPORTED_MODELS` — an exact-match set containing the single string `"eleven_v3"` (`elevenlabs/tts.py:63-66`, used at `:1435-1436`). `eleven_v3_conversational` is not in it, and `_previous_text` is cleared only on `TTSStoppedFrame`, `InterruptionFrame` or `LLMFullResponseEndFrame` (`:1334-1347`) — never between the sentences *inside* one bot turn.

The API rejects it outright. Measured:

```
eleven_v3_conversational + previous_text → 400 validation_error / unsupported_model
    "Providing previous_text or next_text is not yet supported
     with the 'eleven_v3_conversational' model."
eleven_flash_v2_5        + previous_text → 200, 53498 bytes
```

Because the resulting `ErrorFrame` is non-fatal (`api/services/pipecat/event_handlers.py:213-216`), the call continues and **the agent speaks the first sentence of each turn and silently truncates the rest**. Upstream hit this for bare `eleven_v3` and fixed it (`pipecat/CHANGELOG.md:1604-1608`, regression test at `pipecat/tests/test_elevenlabs_tts.py:397`); their fix does not reach the conversational variant.

Fixed in our subclass (§2.1) rather than in pipecat. Clearing `_previous_text` costs only cross-sentence prosody continuity, which this model does not accept anyway, and it avoids a carried patch — which `AGENTS.md` advises against, and which would additionally force a pipecat push plus submodule-pin bump before `make build-api` can pass `check-src`.

**Also report it upstream**, since the exact-match test is the real bug: `eleven_v3_conversational` and any future `eleven_v3_*` need the same suppression. That is a separate contribution, not a blocker for this round.

## 3. What is deliberately not changed

- **No Text-to-Dialogue implementation.** It is no faster (findings §5), and it would mean carrying a new pipecat service for a protocol whose 40-character buffering and 20-second keep-alive rules a phone call violates naturally.
- **No `/v1/convai/conversation`.** It replaces the pipeline rather than serving it.
- **No model-name validation in `check_validity`.** A live check needs `models_read`, which this key does not have, so it would fail for exactly the keys most likely to be in use. The readable runtime error plus the menu in §2.3 cover the same ground without a new failure mode.
- **No runtime transport failover.** Pipecat has `ServiceSwitcherStrategyFailover`, so "403 on handshake → fall back to HTTP" is expressible, but it is more machinery than one model family justifies. Revisit if ElevenLabs ships a second HTTP-only family under a name the prefix rule misses.
- **The WebSocket path for flash is untouched.** It is faster (0.18–0.22 s), it works, and it is what every other ElevenLabs workflow would use.

## 4. Tests

### 4.1 `api/tests/test_elevenlabs_v3_transport.py`, new

Following the existing style in `test_elevenlabs_stt_service_factory.py:178-186` — patch the service class and assert on `call_args.kwargs` rather than constructing a real instance, since a real construction also builds a real `aiohttp.ClientSession()`, which wants a running event loop and otherwise leaks an unclosed session into the suite.

- **Transport selection.** `eleven_v3_conversational` and `eleven_v3` → the HTTP class; `eleven_flash_v2_5` and `eleven_turbo_v2_5` → `ElevenLabsTTSService`. Case and whitespace (`" Eleven_V3 "`) still routes to HTTP.
- **URL handling.** The HTTP branch receives an `https://` base URL with no trailing slash — including the Data Residency form that ends in one — and the WebSocket branch still receives `wss://`.
- **Settings mapping.** `voice`, `model` and `speed` arrive intact, including the `"Name - voice_id"` form.
- **`stability` reaches both** services from the configuration, and a config object *without* the attribute yields `1.0` rather than raising — the M3 regression, and the guard against the hard-coded `0.8` surviving in one branch.
- **`previous_text` is never sent** (the §2.5 regression). Build the service with a fake session — `pipecat/tests/test_elevenlabs_tts.py:366-399` already does this and can be copied — set `_previous_text` to a non-empty string, run one utterance, and assert the request payload has no `previous_text` key.
- **Sample rate.** A `StartFrame(audio_out_sample_rate=8000)` yields `_output_format == "pcm_8000"`, guarding the §2.2 trap directly instead of by prose.
- **Interruption.** An `InterruptionFrame` mid-response produces no further `TTSAudioRawFrame` for that context.

### 4.2 Live check — kept as a script, not a unit test

The reproduction harness from this round, re-run after the change, and extended in two ways the first version was too weak to catch:

- **A multi-sentence turn**, not one line — the §2.5 defect is invisible to a single utterance.
- **Assert on `TTSTextFrame`s, not only audio frames.** The HTTP service is constructed with `push_text_frames=False` (`elevenlabs/tts.py:1242`), so spoken text reaches the LLM context and the transcript *only* through alignment data. v3 does return alignment (§1), so this should pass — but the code degrades silently if it ever stops, and the assertion is what would tell us.

It needs a real key and real network, so it stays a script beside this plan rather than something CI runs.

### 4.3 Regression

`api/tests/` in full, against a throwaway database, compared with the pre-change failure list — the same method as Round 0006, since the `ts_bridge` and `mcp_save_workflow` modules fail in this image for reasons unrelated to us.

## 5. Deployment

1. `cd deploy/shuwa && make build-api` — rebuilds from the fork's working tree. No submodule bump is needed, because §2.5 is fixed in `api/` rather than in pipecat; had it gone into pipecat, that commit would have to be pushed and the pin bumped first or `check-src` fails.
2. Recreate `api`. **This also applies Round 0006's rebase migrations to the live database**, including upstream's `d4b83a1f6c27` telephony trunks table. Expected, but it is the first recreate since the rebase and should not be a surprise.
3. Fix the model name on workflow 13 — `eleven_v3_conversatonal` → `eleven_v3_conversational` — and publish the draft, or set it through the UI now that the value is a menu choice.
4. Verify with a real call to agent 13: listen for the v3 voice, and **make it say something multi-sentence**, which is the only way to see §2.5 from the outside.

**Workflow 13 is the only workflow touched.** The other agents keep MiniMax and will be moved through the Web UI when you decide to, which the settings dialog now supports directly — no data edits and no further deployment for those. Nothing in this change alters a workflow that does not name a v3 model.

## 6. Rollback

Set the model back to `eleven_flash_v2_5` on the workflow. That alone restores service without a deploy, because the transport is chosen from the model name. Reverting the commit is the fuller undo; nothing here changes schema or stored data.

## 7. Risks

- **+0.35 s to first audio on every turn** for workflows using v3. Measured, unavoidable, and the main reason to keep flash as the default. The 0.48–0.61 s figure is a *warm connection*; the first utterance of each call additionally pays connect and TLS on a fresh session.
- **Barge-in is handled, but not free.** An `InterruptionFrame` cancels the process task and with it the in-flight HTTP read, so audio stops (`frame_processor.py:667-668`, `:871-891`). The difference from the WebSocket path is server-side: that one sends `close_context` so ElevenLabs stops generating (`elevenlabs/tts.py:885-889`), while the HTTP path just aborts the socket — so a barge-in on a long sentence may still be billed for the whole sentence.
- **No retry on the HTTP path.** A transient 429 or 5xx yields a non-fatal `ErrorFrame` and that sentence is simply never spoken, with the call carrying on. Worth a single retry inside the subclass later; at minimum the error should be greppable when someone reports a skipped sentence.
- **Usage metrics change key.** They aggregate as `f"{processor}|||{model}"` with the service class name (`pipeline_metrics_aggregator.py:70`, `:100`), so workflow 13's rows move from `ElevenLabsTTSService#0` to `ElevenLabsOwnedSessionHttpTTSService#0`. Expect a discontinuity in per-processor cost reporting.
- **No `language` field exists for ElevenLabs in this codebase** (`registry.py:1023-1046`), and pipecat would drop one for v3 anyway (`ELEVENLABS_MULTILINGUAL_MODELS` is flash and turbo only, `elevenlabs/tts.py:58-61`). Japanese relies on model auto-detection on both transports. Pre-existing and unchanged — but it is the kind of thing that gets blamed on the transport switch when a v3 voice mispronounces something.
- **ElevenLabs may add v3 to the WebSocket later**, making this branch dead weight. The subclass docstring names the exact check that retires it.
- **The prefix rule assumes ElevenLabs keeps naming v3 models `eleven_v3_*`.** A model that supports only HTTP under a different name would fail exactly as today; the readable error is what makes that diagnosable.

## 8. Decisions taken

1. **`stability` is per-workflow, defaulting to 1.0** (§2.4), configurable from the model settings dialog rather than fixed in code. It replaces the hard-coded `0.8` on both transports.
2. **Only workflow 13 is configured in this round**, for implementation and testing. The other agents are moved through the Web UI when wanted; that is now a settings change, not a deployment.

Still worth deciding once it can be heard on a real call, but not blocking: whether **+0.35 s to first audio per turn** is a price worth paying on a live order-taking line. That is a product judgement, and the rollback in §6 is a single settings change if the answer is no.

## 9. Response to the review

`agent/reviews/2026-08-20/260820-044702-elevenlabs-v3-plan-review.md` — 1 Critical, 4 Major, 6 Minor, 2 Nit. All accepted and folded in; two were re-tested against the live API rather than taken on the report's word.

| Finding | Disposition |
|---|---|
| **C1** `previous_text` breaks v3 after sentence one | **Confirmed against the API** (400 `unsupported_model`, quoted in §2.5). Fixed in the subclass — the review's option (a) — for the reasons in §2.5 |
| **M1** alignment unverified, transcript depends on it | **Tested and discharged**: `eleven_v3_conversational` returns both `alignment` and `normalized_alignment`. §4.2 now asserts on `TTSTextFrame` anyway, since the code degrades silently |
| **M2** trailing slash lost with the `wss://` rewrite | Fixed — `.strip().rstrip("/")`, asserted in §4.1 |
| **M3** bare `stability` access breaks a fixture | Fixed — `getattr(..., 1.0)`, with the regression in §4.1 |
| **M4** tests only assert which class was built | §4.1 rewritten: payload, sample-rate, interruption and `stability` tests, patch-based rather than `isinstance` |
| **m1–m4** barge-in billing, no retry, session timeout, metrics key | §2.2 gained the timeout; the rest are recorded in §7 |
| **m5** "affects nothing that exists" overstated | Reworded in §2.4 — it moves exactly one workflow, deliberately |
| **m6** wrong `ServiceConfigurationForm.tsx` citations | Corrected in §2.4 to `:530-537`, `:587`/`:603`, `:855-870` |
| **n1** menu omits turbo/multilingual | Added in §2.3 |
| **n2** no `language` field for a Japanese agent | Recorded in §7 |
| Design: two "v3" rules will drift | The subclass docstring states the invariant that makes unconditional suppression correct (§2.1) |
| Design: retirement check should be actionable | The concrete handshake check is in the docstring (§2.1) |
| Design: deployment ordering if fixed in pipecat | §5 step 1 says why no submodule bump is needed |

The review also identified the strongest argument for the plan, now in §1: **dograh already runs HTTP TTS on live phone calls** — MiniMax is that pattern, and it is most of the fleet.
