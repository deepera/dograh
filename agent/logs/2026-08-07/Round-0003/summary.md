# Round 0003 Summary

## Description

Make MiniMax TTS usable for Japanese: optional `GroupId`, a `language_boost` hint, and a
pronunciation dictionary. Verified with a real voice call. **Incomplete by design at commit
time** — see *Outstanding* below.

## Work done

### Requirements and review (`agent/plans/`, `agent/reviews/`)

- `00-requirements-minimax.md` + review — R1–R5, I1–I4, rewritten from `tmp/issue-b.md` and revised twice (once for the review, once for live API results).
- `01-implementation-minimax.md` + review — phases A–E, revised after the review found the error-handling defect.

### pipecat (submodule, branch `shuwa/minimax-japanese`, commit `cae4178`)

`src/pipecat/services/minimax/tts.py`:

- `pronunciation_dict` added to `MiniMaxTTSSettings`, to the explicit defaults block, and to the request payload as `{"tone": [...]}`.
- `?GroupId=` appended only when a group id is configured.
- A synthesis that yields no audio now reports why. This is the important one: MiniMax rejects a request with **HTTP 200**, `base_resp`, and no `data:` blocks, which the parsing loop skips — previously producing neither audio nor an `ErrorFrame`.

### Dograh

- **`api/services/pipecat/minimax_text.py`** (new) — `parse_pronunciation_dict` and `normalize_language_boost`, deliberately free of pipecat/aiohttp imports so `check_validity` does not pull the runtime pipeline into validation.
- **`registry.py`** — `group_id` optional; `language_boost` and `pronunciation_dict` fields added, with descriptions carrying the two field findings (case sensitivity, romaji-only).
- **`service_factory.py`** — hard 400 on missing `group_id` removed; dictionary parsed, `language_boost` normalised, both forwarded; malformed lines logged.
- **`check_validity.py`** — `group_id` required only for mainland hosts (keyed on hostname); malformed dictionary lines rejected by name; `_check_minimax_api_key` implemented (was `return True`) as a one-character synthesis that parses `base_resp` rather than the HTTP status.
- **`api/tests/test_minimax_japanese.py`** (new) — 17 tests.

## Verification

- 25 tests pass (new file plus the existing MiniMax suite) in the rebuilt image.
- Registration confirmed in the container: `group_id required: False`, both new fields present.
- **Real call**: workflow 10 (duplicate of 2, TTS → MiniMax, LLM/STT unchanged), 99s, run 184 completed, `MiniMaxOwnedSessionTTSService#0|||speech-2.8-hd`, no TTS errors. The agent was configured with mis-cased `language_boost` and a full-width `／` on purpose; both were corrected on the way to the wire, and the request carried no `?GroupId=`.
- A/B audio for the listening check left in `tmp/minimax-11tama-{plain,boost,boost-dict}.wav`.
- Workflow 10 left in place at the requester's instruction.

## Outstanding

**Phase D was not performed.** The pipecat commit `cae4178` exists only in the local
submodule. Until it is pushed to `deepera/pipecat` and `.gitmodules` is repointed, this
repository pins upstream `2b2b9d52`, which does not contain the change: a fresh clone builds
an image without the MiniMax fixes, while the running deployment has them. Pushing also flips
the submodule from public HTTPS to private SSH — see `AGENTS.md`.

The listening check (requirements §7.5) is likewise open; it is the only evidence that can
confirm R3, and it needs ears.

## Notes for future reference

- **A rejected MiniMax synthesis returns HTTP 200.** The verdict is in `base_resp`, and with no `data:` blocks the streaming parser finds nothing. Any code reading this API must treat "no audio produced" as an error condition in its own right.
- **MiniMax TTS output is non-deterministic** — identical requests return different audio, and duration jitter (1311–1486 ms across three runs of the same phrase) swamps the difference a changed reading makes. Byte, hash and duration comparisons are all useless for verifying pronunciation; only listening works.
- **The API validates the dictionary's shape but not its sense**: a kana replacement is accepted with `status_code 0` and then read wrongly. The field description is the only guardrail.
- **`language_boost` is case-sensitive** (`"japanese"` → `2013`) and reached us from a free-text field, so the factory corrects known values rather than letting the call fail.
- Two of the source document's three pipecat edits were needed; `language_boost` was already supported upstream. Checking before patching has now paid off in two consecutive rounds.
