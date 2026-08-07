# Review — Implementation plan for MiniMax TTS

Reviewing `agent/plans/2026-08-07/Round-0003/01-implementation-minimax.md`.

**Verdict:** the phase ordering is right and the code is specific enough to execute. One
finding is serious enough to change Phase A: **the error-handling improvement as written
fixes a branch that never fires**, and the failure it was meant to catch produces silence
with no diagnostic at all. Issue 1 must be resolved before implementation; 2–4 will each cost
a debugging cycle; 5–8 are notes.

## Issues

### 1. A5 patches the wrong branch — a rejected synthesis yields silence, not an error — **high**

A5 adds the response body to the `response.status != 200` branch. That branch does not fire
for the errors this round can actually produce. Verified against the live API — a streaming
request with a bad `language_boost`:

```
HTTP 200 | content-type: application/json
{"base_resp":{"status_code":2013,"status_msg":"invalid params, invalid params: language_boost"}}
```

Now follow that through `run_tts` (`tts.py:412-445`): the loop scans the buffer for `b"data:"`
and this body has none. No block is ever extracted, the generator finishes, and the method
yields **no audio and no `ErrorFrame`**. The caller cannot distinguish it from a successful
silent synthesis.

So the two most likely misconfigurations this round introduces — a mis-cased `language_boost`
and a malformed `pronunciation_dict` — both end as a voice agent that simply stops speaking,
with nothing in the logs. That is the exact failure mode the requirements' R5 was written to
prevent, arriving through a path R5 does not cover, and A5 as drafted would not have caught
it either.

**Refinement:** Phase A must detect the non-streaming error body. Concretely: if the response
body does not contain a `data:` block (or a parsed chunk carries
`base_resp.status_code != 0`), yield an `ErrorFrame` naming `status_code` and `status_msg`.
This is the single most valuable change in the round — everything else is plumbing that fails
loudly on its own.

### 2. Phase C runs against an image that predates Phase A — **medium**

The test command uses `shuwa/dograh-api:latest`, but Phases A and B are edits on disk. Test 1
imports `MiniMaxTTSSettings(pronunciation_dict=...)`, a field that only exists in the image
after a rebuild, so the suite fails with a `TypeError` that looks like a code error and is
not.

**Refinement:** insert `cd ../deploy/shuwa && make build-api` between B and C, and note that
`check-src` warns (not fails) about uncommitted submodule changes, which is what makes this
intermediate build possible at all.

### 3. The payload test needs two mechanics the plan omits — **medium**

Driving `run_tts` directly, as test 1 requires, skips `start()` — which is where
`_audio_sample_rate` is set (`tts.py:~344`). Without it the captured `audio_setting.sample_rate`
is `0`, so an assertion on the body either fails confusingly or silently asserts the wrong
thing. The source document's own snippet sets `svc._audio_sample_rate = 8000` by hand for
exactly this reason.

Second, `run_tts` is wrapped in `@traced_tts`; confirm it is inert without tracing configured
before building assertions on top of it.

**Refinement:** state both in Phase C so they are handled once rather than rediscovered.

### 4. B1's helper placement is deferred when it should be decided — **medium**

The plan puts two pure string functions in `api/services/pipecat/minimax_tts.py` — a module
that imports `aiohttp` and pipecat's TTS service — and then imports them into
`check_validity.py`, a configuration-layer module. The plan flags this as "noted rather than
decided", with the reasoning that the app already imports the factory so the cost is
theoretical.

The cost is theoretical; the layering is not. `check_validity` currently imports provider SDKs
for *validation*, not the runtime pipeline, and this would be the first import pulling the
pipecat service graph into it. A small standalone module with no pipecat import costs nothing
and keeps the direction of dependency honest.

**Refinement:** decide it — a helper module without runtime imports, imported by both callers.

### 5. `language_boost` has no conflict with pipecat's own derivation — **no action, worth recording**

pipecat maps `params.language` onto `language_boost` (`tts.py:266-270`). That looked like a
possible conflict with B3 passing the value explicitly, but it is not: the mapping sits inside
`if params is not None:` **and** `if not settings:`, and Dograh passes `settings=`. Our value
is authoritative.

Worth a line in the plan so the next reader does not re-derive it — the two settings paths in
this file are easy to confuse.

### 6. Generated UI client — **low**

`ui/src/client/types.gen.ts` carries per-provider field literals and will not know the two new
fields. Nothing at runtime depends on it (the form is schema-driven), so regeneration is
optional exactly as in Round 0002 — but say so, or someone will wonder whether the UI needs
rebuilding.

### 7. Bound the validator probe — **low**

The watch-out notes that `_check_minimax_api_key` now costs a billable synthesis per save. Add
the other half: give it an explicit short timeout, matching the `timeout=10.0` the neighbouring
validators use. A save that hangs on MiniMax is a worse experience than one that fails fast.

### 8. `branch` in `.gitmodules` invites `--remote` — **low**

Phase D adds `branch = shuwa/minimax-japanese`. That is right for provenance, but it makes
`git submodule update --remote` move the pin to the branch tip, which is never what anyone
wants mid-round. Worth one sentence: the recorded commit is authoritative; `--remote` is not
part of any workflow here.

## Also checked, no issue

- **Phase ordering** is forced by real constraints (payload test needs A; the pin must exist on the fork before it is referenced), and the plan states them rather than asserting the order.
- **No existing test asserts the removed HTTP 400**, so nothing needs deleting — verified in `test_minimax_service_factory.py`.
- **`text_filters` / `silence_time_s`** are correctly called out as must-survive: they are what keeps function-call XML out of spoken audio.
- **Rollback reasoning is sound** — making `group_id` optional widens the schema, so saved configurations keep validating and no migration is needed.
- **The listening test** is correctly marked un-automatable, with the non-determinism evidence behind it rather than as an assertion.

---

## Response (plan updated)

All eight issues accepted.

| Issue | Resolution in the plan |
|---|---|
| 1 — A5 patched the wrong branch | **A5 rewritten** and promoted to "the most valuable change in the round", opening with the verified HTTP-200 error body and tracing it through the `b"data:"` scan to show why the generator ends silently. Two changes now required: keep the non-200 branch but include the body, and detect the 200-with-`base_resp` case — with the acceptance condition stated as *never end quietly with zero audio frames*, whatever body shape caused it. |
| 2 — Phase C ran against a stale image | New **Phase A′**: `make build-api` between B and C, with the note that `check-src` only warns on uncommitted submodule changes, which is what makes an intermediate build possible at all. |
| 3 — payload-test mechanics | **C1** now names both: set `_audio_sample_rate` (skipped by calling `run_tts` directly, as the source snippet had to), and confirm `@traced_tts` is inert without tracing. Added **C1b**, a regression test feeding the exact HTTP-200 error body and asserting an `ErrorFrame` rather than an empty generator — the test that would have caught issue 1. |
| 4 — helper placement deferred | Decided: a new `api/services/pipecat/minimax_text.py` with **no pipecat or aiohttp imports**, so `check_validity` does not become the first edge pulling the runtime pipeline into validation. The reasoning is in B1 rather than in a watch-out. |
| 5 — `language_boost` derivation | Recorded as a watch-out with the reason it is *not* a conflict (`if params is not None:` and `if not settings:`; Dograh passes `settings=`), so the next reader does not re-derive it. |
| 6 — generated UI types | Watch-out: optional, form is schema-driven, same as Round 0002. |
| 7 — validator probe bound | Watch-out extended: one-character text, no retry, explicit `timeout=10.0`. |
| 8 — `branch` invites `--remote` | Phase D.3 now states the recorded commit is authoritative and `--remote` is not part of any workflow here. |

Issue 1 changed what the round is worth: without it, the two misconfigurations this work
makes possible both end as an agent that stops speaking with nothing in the logs — which is
the failure R5 exists to prevent, arriving by a path R5 does not cover.

**Status: ready to implement.** The remaining prerequisite is unchanged from the requirements
— a workflow pointed at MiniMax TTS for acceptance §7.3 and §7.5–7.7.
