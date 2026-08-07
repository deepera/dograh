# Requirements — MiniMax TTS for Japanese

## 1. Purpose and baseline

Make Dograh drive MiniMax TTS correctly for Japanese. Three capabilities are missing today,
and the second is the root cause of the mispronunciation problem that prompted this work.

Restated in English from `tmp/issue-b.md` ("Dograh 适配 MiniMax TTS — 代码改动说明",
2026-08-01, baseline Dograh 1.42.0), re-verified against this tree and **re-designed**: the
source ships its pipecat changes as a `_patches/` file copied over `site-packages` in the
Dockerfile. We modify the code directly instead — see §3.

| | Source document | This repository |
|---|---|---|
| Dograh | 1.42.0 (`ghcr.io` image) | **1.44.0**, branch `shuwa-main` |
| pipecat | image-installed site-packages | submodule `dograh-hq/pipecat` @ `2b2b9d52`, fork push URL `deepera/pipecat` |
| Status | verified working by the author's team | not implemented |

Scope is MiniMax **TTS** only. MiniMax also exists as an LLM provider in this codebase
(`service_factory.py:1118`); it is untouched. Voice ids, the pronunciation dictionary's
contents and the API key are configuration, supplied by the requester.

**The API behaviour below is verified, not reported.** A MiniMax key was exercised against
`https://api.minimax.io/v1/t2a_v2` on 2026-08-07: every claim in the source document
reproduced, the `pronunciation_dict` payload shape the round depends on was confirmed
accepted (and a wrong shape confirmed rejected), and streaming was measured. Two findings the
source does not mention changed this plan — output is **non-deterministic** (§7.5) and the
API **accepts kana replacements it will then read wrongly** (§2.1). Results are quoted inline
where they bear on a requirement.

## 2. Functional requirements

| # | Requirement |
|---|---|
| **R1** | `group_id` is optional. A configuration that leaves it blank saves without error and reaches the international endpoint with **no** `GroupId` query parameter. |
| **R2** | The TTS configuration exposes `language_boost`, and its value is sent on every synthesis request. |
| **R3** | The TTS configuration accepts a pronunciation dictionary, one `表記/読み` pair per line, and sends it as `pronunciation_dict: {"tone": [...]}`. |
| **R4** | No other TTS or LLM provider changes behaviour, including the MiniMax **LLM** provider. |
| **R5** | A MiniMax TTS configuration is checked when it is **saved**, not first heard. A wrong key, unreachable endpoint or malformed dictionary line is reported in the form; it must not reach a live call. |

R5 exists because this round removes a guard. `_check_minimax_api_key`
(`check_validity.py:547`) is a stub that returns `True`, so the `group_id` test at `:195` is
today the only thing a MiniMax configuration must clear. R1 relaxes that test — and without
R5 the provider would have **no** save-time validation at all, turning every configuration
error into silence in the middle of a call, which a caller cannot distinguish from a hang.

### 2.1 Why each one matters

These are field findings from the source author, and they explain the shape of the
requirements rather than merely justifying them:

- **`GroupId` breaks the international endpoint.** `api.minimax.io` binds the group to the API key and rejects the parameter; omitting it succeeds. Only the mainland endpoint (`api.minimaxi.*`) wants it. Dograh currently *requires* `group_id` in two places, so the international endpoint cannot be configured at all. *Verified: no parameter → `status_code 0 success`; `?GroupId=123456` → `1004 token not match group`.*
- **`language_boost` is the Japanese fix.** Without it MiniMax analyses Japanese text with its default language frontend and misreads counter expressions — 「11玉」 being the reported case. The value is a **case-sensitive** enum. *Verified: `"Japanese"`, `"ja"`, `"auto"` all return `status_code 0`; `"japanese"` returns `2013 invalid params`.* This is the live failure I3.4's casing fix prevents.
- **The `pronunciation_dict` payload shape is `{"tone": [...]}`.** *Verified: that shape returns `status_code 0`; a bare list returns `2013 invalid params, Mismatch type`.* The round rests on this shape, and it now rests on a request rather than on a report — and a mistake here fails loudly rather than silently.
- **Pronunciation replacements must be romaji — but the API will not say so.** `11玉/juuichitama` works; kana replacements (`じゅういちたま`, `ジュウイチタマ`) read wrongly, per the source author. *Verified: a kana replacement is **accepted** with `status_code 0`.* So MiniMax validates the dictionary's shape and not its sense: a bad entry is indistinguishable from a good one at the API. Nothing catches this but the field description (I2.3) and the operator's ears (§7.5).

## 3. Where the changes live — the one real design decision

Two of the three capabilities need code inside pipecat:

| Capability | pipecat @ `2b2b9d52` | Verdict |
|---|---|---|
| `language_boost` | **already supported** — settings field at `services/minimax/tts.py:113`, sent at `:395` | no pipecat change; Dograh simply never exposes or forwards it |
| `pronunciation_dict` | absent from `MiniMaxTTSSettings` and from the payload built at `:388` | pipecat change required |
| optional `GroupId` | `self._base_url = f"{base_url}?GroupId={group_id}"` unconditionally at `:310` | pipecat change required |

Three ways to get those two changes, and the choice matters more than the code:

1. **Patch `site-packages` from the Dockerfile** (the source's `_patches/minimax_tts.py` + `COPY`). Rejected, and it is the reason this document is a rewrite: the patched file is invisible to the submodule, so nothing records which pipecat revision it was cut from. The next bump silently reverts or, worse, silently conflicts.
2. **Override in Dograh's existing subclass.** `MiniMaxOwnedSessionTTSService` (`api/services/pipecat/minimax_tts.py`) already extends the pipecat service to own its aiohttp session, so it looks like the natural home. It is not: `run_tts` (`tts.py:347`) builds the payload inline and posts it in the same method, with no hook between. Overriding means duplicating ~70 lines including the streaming loop, which rots on every upstream change; the alternative — wrapping the session so `post()` mutates the JSON on the way out — hides a protocol change inside a lifecycle class.
3. **Edit the `pipecat` submodule directly.** ✅ **Chosen.** Both changes are small, additive, and genuinely belong in the service they modify. The fork (`deepera/pipecat`) is already wired as the push URL.

The cost of (3) is real and is now written down in `AGENTS.md` ("The `pipecat` submodule"):
the fork must be pushed **before** the SHA is committed here, `.gitmodules` must switch from
`dograh-hq` to `deepera`, and every future bump means rebasing these commits. **I4** covers
the mechanics.

**Also propose both upstream.** Optional `GroupId` is arguably an upstream bug — pipecat
cannot currently reach MiniMax's international endpoint at all — and `pronunciation_dict` is
a plain API field the service does not yet expose. If upstream takes them, the fork
disappears and so does the maintenance. Carry the fork until then.

## 4. Implementation requirements

### I1 — pipecat: `pronunciation_dict` and optional `GroupId`

In `pipecat/src/pipecat/services/minimax/tts.py`:

1. Add to `MiniMaxTTSSettings` (beside `language_boost`, `:113`):
   `pronunciation_dict: list[str] | None | _NotGiven = field(default_factory=lambda: NOT_GIVEN)`,
   documented in the class docstring's `Parameters:` block as the file's style requires.
2. **Add `pronunciation_dict=None` to the explicit defaults block in `__init__` (`:236`)**, which enumerates every field — `language_boost=None` among them. Skipping it leaves the `NOT_GIVEN` sentinel as the effective default: harmless under the guard in the next point, but a trap if that guard is ever simplified to the `is not None` form its neighbour uses, which would leak the sentinel into the JSON body.
3. In `run_tts`, after the `language_boost` injection (`:395`), add the value when it is a non-empty list — `payload["pronunciation_dict"] = {"tone": [...]}`. An `isinstance(list)` test rejects both the `NOT_GIVEN` sentinel and an empty configuration in one condition.
4. In `__init__` (`:310`), append the query parameter only when a group id is present:
   `self._base_url = f"{base_url}?GroupId={group_id}" if group_id else base_url`.
5. **Log MiniMax's response body on a failed synthesis.** The error path currently yields `ErrorFrame(error=f"MiniMax TTS error: HTTP {status}")` and discards the body, which is where MiniMax explains itself (`invalid params`, `token not match group`). Without it, a rejected request is indistinguishable from a request that changed nothing audible — see acceptance §7.5.

Follow the submodule's own conventions (`pipecat/AGENTS.md`): Google-style docstrings, ruff
at line length 100, and a changelog entry if one is expected for the fork's branch.

### I2 — Dograh configuration (`api/services/configuration/registry.py`)

In `MiniMaxTTSConfiguration` (`:1332`):

1. `group_id` (`:1356`) gains `default=""`, making it optional, with a description that says *why* it should be blank for `api.minimax.io` and when it is required.
2. New `language_boost: str = Field(default="", ...)` with `examples` (`"Japanese"`, `"English"`, `"Chinese"`, `"auto"`) and `allow_custom_input: True`. The description must state that the value is case-sensitive, since `"japanese"` is rejected by the API.
3. New `pronunciation_dict: str = Field(default="", ...)` with `json_schema_extra={"multiline": True}`, described as one `表記/読み` pair per line. The description must state **romaji only, and that MiniMax accepts kana silently** — a kana entry returns `status_code 0` and then reads wrongly (§2.1), so this sentence is the only thing standing between an operator and a dictionary that appears to do nothing.

No frontend work: the form is generated from this schema, and `multiline` already renders a
`Textarea` (`ui/src/components/ServiceConfigurationForm.tsx:834`) — verified, not assumed.

### I3 — Dograh wiring (`api/services/pipecat/service_factory.py`, `check_validity.py`)

1. **Remove the hard failure** at `service_factory.py:800-805`, which raises HTTP 400 when `group_id` is blank, and pass `group_id or ""` through.
2. Parse the dictionary text into the list pipecat expects: split on newlines, strip whitespace, drop blanks, and keep lines containing a separator — **both `/` and the full-width `／`**, which is what a Japanese IME produces and what an operator entering Japanese will type without noticing. Normalise `／` to `/` before sending. Pass `pronunciation_dict=<list> or None` and `language_boost=<value> or None` into `MiniMaxTTSSettings` (`:825`).
3. **Do not drop malformed lines silently.** A line with no separator is a typo, and dropping it quietly produces exactly the outcome §2.1 warns about — the operator hears no change and concludes the feature does not work. Report them: a save-time validation message naming the offending line (R5), and a log line at synthesis for anything that slips through.
4. **Normalise `language_boost` casing.** The value is case-sensitive at the API (`"japanese"` → `invalid params`), it comes from a free-text field, and the failure lands mid-call. Where the configured value matches a known token case-insensitively, send the canonical casing; otherwise pass it through untouched. This fixes the likeliest operator error without binding us to MiniMax's catalogue — see §5 for why a strict enum is still refused.
5. **`check_validity.py:195-206` carries a second, independent `group_id` check** that returns a validation error before the key is ever tested — changing the registry alone leaves saving broken. Require it only for the mainland endpoint. Key the test on the **hostname** (`urlparse(base_url).netloc`), not on a substring of the whole URL: a bare `"minimaxi" in base_url` test would also match a path, a query value, or a future host that merely contains those letters.
6. **Implement `_check_minimax_api_key` (`:547`), today a `return True` stub** — R5. Attempt a minimal synthesis against the configured `base_url` with the configured voice, so one probe covers key, endpoint and voice together. Two properties matter:
   - **Parse the body, not the status.** *Verified: every failure observed arrived as **HTTP 200** with the error inside `base_resp` — `1004 token not match group`, `2013 invalid params`.* A status-only check would pass a configuration that cannot synthesise — the same trap the Anthropic validator hit with a gateway in Round 0002. Treat `base_resp.status_code == 0` as the only success.
   - **Reject only what is clearly the caller's fault** (authentication and group-mismatch codes such as `1004`, and `2013` for a malformed request we built). Anything else — quota, transient upstream failure, an unrecognised code — is accepted with a log rather than blocking a save, because MiniMax's code list is not something we track.

### I4 — Submodule mechanics

1. Commit the I1 changes inside `pipecat/`, on a **named branch** off the pinned commit — not a detached HEAD. The branch must exist on the fork: a commit pushed without a ref pointing at it can be garbage-collected, taking the pin with it.
2. Push that branch to `deepera/pipecat` (already the push URL for `origin` in that submodule; the setting lives in `.git/modules/pipecat/config`, is not cloned, and is documented in `AGENTS.md`).
3. Switch `.gitmodules` `url` to `git@github.com:deepera/pipecat.git`, add a `branch` key naming the fork branch, run `git submodule sync`, and commit the new pin in `dograh-shuwa` — **after** the push, or clones break with `reference is not a tree`.
4. **Record the access change.** This flip moves the submodule from public HTTPS (`dograh-hq`) to private SSH (`deepera`). Anyone cloning `dograh-shuwa` — or the workspace superproject, which reaches pipecat through it — will then need a GitHub account with access to the fork and a working SSH key, where today `git clone --recurse-submodules` works for anyone. Add this to the *The `pipecat` submodule* section of `AGENTS.md` as part of the change, not afterwards.
5. Rebuild the API image (`cd ../deploy/shuwa && make build`). `make build-api` runs `check-src`, which refuses to build when the submodule checkout and the recorded commit disagree — but only **warns** about uncommitted submodule changes. Iterating on uncommitted pipecat edits is therefore fine; the **acceptance run in §7 must use an image built after step 2**, or "it worked" refers to code no recorded revision contains.

The source also restarts `api.services.telephony.ari_manager` after recreating the container.
Confirm whether this deployment runs that process at all before adopting the step — the
shuwa stack does not use ARI telephony.

## 5. Out of scope

- The MiniMax **LLM** provider (`service_factory.py:1118`).
- Voice ids, dictionary contents, endpoint choice, and the API key — configuration, not code.
- Validating `language_boost` against a **closed enum** server-side. The examples list plus `allow_custom_input` is deliberate: MiniMax's accepted set changes faster than our release cycle. Note this is narrower than it first appears — I3.4 still corrects the casing of values we recognise, because refusing to constrain the *set* is not a reason to let a known-good value fail over capitalisation.
- Validating that replacements are romaji. Stated in the field description; enforcing it would reject legitimate Latin-script entries.

## 6. Open questions

1. **Does a blank `group_id` break the mainland endpoint's error path?** The requirement makes the field optional globally and only *validates* it for mainland hosts. A mainland configuration saved with a blank group id will fail at synthesis rather than at save time. Acceptable, or should the save-time check stay strict for those hosts? (I3.3 assumes strict-for-mainland, which preserves today's behaviour there.)
2. ~~**Is `pronunciation_dict` supported by both models?**~~ Resolved: `speech-2.8-turbo` accepts the dictionary and `language_boost`, streaming and non-streaming, `status_code 0`.
3. **Upstream appetite.** Whether pipecat wants these two changes decides how long we carry the fork. Worth asking before the fork accumulates more.
4. ~~**MiniMax's error semantics are unverified by us.**~~ Resolved for the codes that matter: failures arrive as HTTP 200 with `base_resp.status_code` set (`1004`, `2013` observed). The full code list is still not something we track, so I3.6 keeps its lenient default for unrecognised codes.

### Prerequisite — satisfied

A working key was tested on 2026-08-07 (§1). Streaming — the mode pipecat uses — returns the
first audio chunk in **0.42–0.55s** at 8 kHz mono PCM on both models, which needs no
resampling for telephony and is comfortably inside a voice budget. What remains before §7.3–7.7
can run is a **workflow configured to use MiniMax TTS**; the live deployment uses
`azure_speech` throughout, so one must be pointed at MiniMax (a duplicate agent, as in Round
0002, keeps the live one untouched).

## 7. Acceptance

1. **Fields registered** — against the running api container:

   ```bash
   docker exec shuwa-api-1 python -c "
   from api.services.configuration.registry import REGISTRY, ServiceType
   c = [x for n, x in REGISTRY[ServiceType.TTS].items() if 'minimax' in str(n).lower()][0]
   print(sorted(c.model_fields))
   print('group_id required:', c.model_fields['group_id'].is_required())"
   ```

   Expected: the field list contains `language_boost` and `pronunciation_dict`, and
   `group_id required: False`.

2. **Request body is correct (the decisive check)** — as an automated test in `api/tests/`, not a manual snippet: drive `MiniMaxOwnedSessionTTSService.run_tts` with a stub aiohttp session and assert the captured request. With `group_id=""`, `language_boost="Japanese"` and one dictionary entry, expect the URL to carry **no** `?GroupId=`, and the payload to contain `"language_boost": "Japanese"` and `"pronunciation_dict": {"tone": ["東京/toukyou"]}`. Assert the negative case too — a blank dictionary must not add the key at all.
3. **Save path (R1, R5)** — save a MiniMax TTS configuration with `group_id` blank and the international endpoint; it must succeed. Repeat against a mainland `base_url` and confirm the group-id requirement still applies there. Then save with a deliberately wrong API key and confirm it is **rejected in the form**, not at call time.
4. **Malformed input is reported (R5)** — save a dictionary containing a line with no separator and confirm the message names that line; save one using the full-width `／` and confirm it is accepted and applied.
5. **Japanese pronunciation (R2, R3)** — synthesize a phrase containing the reported failure case (`11玉`) with `language_boost="Japanese"` and a `11玉/juuichitama` entry, and **listen to the result**.

   *Listening is not one option among several — it is the only one.* MiniMax output is
   **non-deterministic**: two identical requests return different audio (verified), so
   comparing bytes or hashes across configurations proves nothing. Duration does not rescue
   it either — three runs of `11玉` plain spanned 1311–1486 ms against 1277–1532 ms with the
   dictionary, so run-to-run jitter swamps the difference a changed reading would make. And
   §2.1 shows the API accepts a bad entry as readily as a good one. No automated signal
   available to us distinguishes "the dictionary worked" from "the dictionary was ignored".

   **Read the logs for the same synthesis** (I1.5): that is what separates a *rejected*
   request from an accepted one that changed nothing audible.
6. **Casing is corrected (I3.4)** — configure `language_boost` as `japanese` and confirm synthesis succeeds rather than failing with `invalid params`.
7. **No regression (R4)** — one call on the existing `azure_speech` TTS configuration, and confirm the MiniMax LLM branch is untouched.
