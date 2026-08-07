# Implementation plan — MiniMax TTS for Japanese

Implements `00-requirements-minimax.md` (R1–R5, I1–I4). That document holds the *what* and
the API evidence; this one is the working order, the code, and the checks. Read §3 of the
requirements first if the pipecat-vs-subclass decision is unfamiliar — it determines the
shape of everything below.

## 0. Order, and why

Five phases. The order is forced by two facts: the payload test cannot pass until pipecat
changes, and the recorded submodule commit must exist on the fork before it is referenced.

| Phase | Work | Why here |
|---|---|---|
| **A** | pipecat edits (uncommitted) | everything else depends on the new settings field |
| **B** | Dograh edits | needs A to import cleanly |
| **C** | tests | needs an image built from A + B |
| **D** | publish pipecat, repoint `.gitmodules`, document | only once A is proven by C |
| **E** | rebuild, deploy, verify against acceptance | must run on an image built after D |

Iterating between A–C with uncommitted pipecat edits is fine: `check-src` warns rather than
fails. The **acceptance run in E must follow D**, or "it worked" refers to code no recorded
revision contains.

## Phase A — pipecat (`pipecat/src/pipecat/services/minimax/tts.py`)

Branch off the pinned commit: `git -C pipecat switch -c shuwa/minimax-japanese 2b2b9d52`.

**A1. Settings field** — after `language_boost` (`:113`):

```python
    pronunciation_dict: list[str] | None | _NotGiven = field(default_factory=lambda: NOT_GIVEN)
```

Add it to the class docstring's `Parameters:` block, matching the file's Google style:

```
        pronunciation_dict: Replacement pairs as "text/reading", sent as
            {"tone": [...]}. Readings must be romaji for Japanese.
```

**A2. Explicit default** — in `__init__`'s `default_settings = self.Settings(...)` block
(`:236`), which enumerates every field:

```python
            language_boost=None,
            pronunciation_dict=None,        # ← add
```

Without this the effective default is the `NOT_GIVEN` sentinel. A3's guard tolerates it, but
the block is the file's single source of defaults and the sentinel would leak the moment the
guard is simplified.

**A3. Payload injection** — in `run_tts`, after the `language_boost` block (`:395-396`):

```python
        # A dictionary is only meaningful as a non-empty list; the isinstance test
        # rejects the NOT_GIVEN sentinel and an empty configuration together.
        if isinstance(self._settings.pronunciation_dict, list) and self._settings.pronunciation_dict:
            payload["pronunciation_dict"] = {"tone": self._settings.pronunciation_dict}
```

**A4. Optional GroupId** — `__init__` (`:310`):

```python
        self._base_url = f"{base_url}?GroupId={group_id}" if group_id else base_url
```

**A5. Report a rejected synthesis instead of returning silence.** This is the most valuable
change in the round; everything else fails loudly on its own.

A rejected request does **not** arrive as a non-200. Verified against the live API — a
streaming request with a mis-cased `language_boost`:

```
HTTP 200 | content-type: application/json
{"base_resp":{"status_code":2013,"status_msg":"invalid params, invalid params: language_boost"}}
```

There is no `data:` prefix in that body. `run_tts`'s loop (`:412-445`) scans the buffer for
`b"data:"`, finds nothing, extracts no block, and the generator ends — **no audio, and no
`ErrorFrame`**. A caller cannot tell it apart from a successful silent synthesis, so the two
misconfigurations this round makes possible (mis-cased `language_boost`, malformed
`pronunciation_dict`) both surface as an agent that simply stops speaking, with nothing in
the logs.

Two changes, therefore:

1. Keep the existing non-200 branch (`:402-404`) but include the body, truncated:
   `f"MiniMax TTS error: HTTP {response.status}: {(await response.text())[:500]}"`.
2. **Detect the HTTP-200 error body.** After the stream is consumed, if no audio was produced,
   parse what arrived: a payload carrying `base_resp.status_code != 0` must yield an
   `ErrorFrame` naming `status_code` and `status_msg`. Also check `base_resp` on any parsed
   `data:` chunk, in case MiniMax reports mid-stream. The condition to avoid is *ending
   quietly with zero audio frames* — whatever the shape of the body that caused it.

## Phase A′ — build for testing

Phases A and B are edits on disk; the test image is not. Rebuild before Phase C, or the
payload test fails on `MiniMaxTTSSettings(pronunciation_dict=...)` with a `TypeError` that
looks like a code error and is not:

```bash
cd ../deploy/shuwa && make build-api
```

`check-src` **warns** about uncommitted submodule changes rather than failing, which is
exactly what makes this intermediate build possible. The acceptance build in Phase E is the
one that must follow the fork push.

Run `uv run ruff check` / `ruff format --check` in the submodule (line length 100), and add a
changelog entry if the fork's branch expects one (`pipecat/CHANGELOG.md`).

## Phase B — Dograh

**B1. Shared helpers** — a new module `api/services/pipecat/minimax_text.py` holding two pure
functions with **no pipecat or aiohttp imports**. Both the factory and the validator need
them, and the validator must reject exactly what the factory would drop.

The obvious home looks like the existing `minimax_tts.py`, but that module imports pipecat's
TTS service and aiohttp, and `check_validity.py` is a configuration-layer module: importing
it there would be the first edge pulling the runtime pipeline into validation. A module with
no runtime imports keeps the dependency pointing the right way and costs nothing.

```python
JAPANESE_SEPARATORS = ("/", "／")          # a Japanese IME produces the full-width form

def parse_pronunciation_dict(text: str) -> tuple[list[str], list[str]]:
    """Split the configured dictionary into (entries, rejected_lines).

    One "text/reading" pair per line. The full-width solidus is normalised, since it
    is what a Japanese keyboard produces and MiniMax does not accept it.
    """

def normalize_language_boost(value: str) -> str:
    """Return MiniMax's canonical casing for a known token, else the value unchanged.

    The API is case-sensitive ("japanese" is rejected) and the value comes from a
    free-text field, so a case mismatch would otherwise fail mid-call.
    """
```

`normalize_language_boost` matches case-insensitively against the values offered in the
registry (`Japanese`, `English`, `Chinese`, `auto`, plus ISO forms like `ja`) and passes
anything else through untouched — new MiniMax tokens must keep working.

**B2. Registry** (`api/services/configuration/registry.py:1332`) — in
`MiniMaxTTSConfiguration`:

- `group_id`: add `default=""`; description explains that the international endpoint (`api.minimax.io`) rejects the parameter and only the mainland endpoint needs it.
- new `language_boost: str = Field(default="", ...)`, `examples: ["Japanese", "English", "Chinese", "auto"]`, `allow_custom_input: True`, description stating the value is case-sensitive.
- new `pronunciation_dict: str = Field(default="", ...)`, `json_schema_extra={"multiline": True}`, description: one `表記/読み` pair per line, **readings in romaji — MiniMax accepts kana and then reads it wrongly**.

**B3. Factory** (`api/services/pipecat/service_factory.py:799-833`):

```python
        group_id = getattr(user_config.tts, "group_id", None) or ""      # was: raise HTTP 400
        ...
        entries, rejected = parse_pronunciation_dict(
            getattr(user_config.tts, "pronunciation_dict", "") or ""
        )
        for line in rejected:
            logger.warning(f"MiniMax pronunciation dictionary: ignoring malformed line {line!r}")
        language_boost = normalize_language_boost(
            getattr(user_config.tts, "language_boost", "") or ""
        )
        ...
            settings=MiniMaxTTSSettings(
                model=user_config.tts.model,
                voice=voice,
                speed=speed,
                language_boost=language_boost or None,
                pronunciation_dict=entries or None,
            ),
```

Delete the `if not group_id: raise HTTPException(400, ...)` block at `:800-805`.

**B4. Validator** (`api/services/configuration/check_validity.py`):

- `:195-206` — require `group_id` only for mainland hosts, keyed on the hostname:
  ```python
  host = urlparse(getattr(service_config, "base_url", "") or "").netloc
  if host.endswith("minimaxi.chat") or host.endswith("minimaxi.com"):
      if not getattr(service_config, "group_id", None):
          return [...]                      # unchanged message
  ```
- same place — reject malformed dictionary lines, naming the line (R5):
  ```python
  _, rejected = parse_pronunciation_dict(getattr(service_config, "pronunciation_dict", "") or "")
  if rejected:
      return [{"model": service_name,
               "message": f"pronunciation_dict line is missing a '/' separator: {rejected[0]!r}"}]
  ```
- `_check_minimax_api_key` (`:547`), today `return True` — implement R5:
  ```python
  def _check_minimax_api_key(self, model, api_key, service_config=None) -> bool:
      # One probe covers key, endpoint and voice. MiniMax answers HTTP 200 and puts
      # the verdict in base_resp, so the status code proves nothing on its own.
      ...
      code = body.get("base_resp", {}).get("status_code")
      if code == 0:
          return True
      if code in (1004, 2013):          # bad key / group mismatch / malformed request
          raise ValueError(...)          # name the status_msg
      return True                        # quota, transient, unknown → accept with a log
  ```
  Add `ServiceProviders.MINIMAX.value` to the `service_config` pass-through tuple at `:235`,
  or the validator cannot see `base_url`, `voice` or `group_id`.

## Phase C — tests (`api/tests/`)

Extend `test_minimax_service_factory.py` (existing; nothing in it asserts the removed 400, so
no test needs deleting) and add cases for the new surface:

1. **Payload, the decisive test.** Drive `MiniMaxOwnedSessionTTSService.run_tts` with a stub aiohttp session capturing `(url, json)`. Assert with `group_id=""`, `language_boost="Japanese"`, one entry: the URL has **no** `?GroupId=`, and the body carries `"language_boost": "Japanese"` and `"pronunciation_dict": {"tone": ["11玉/juuichitama"]}`. Assert the negative too — a blank dictionary adds **no** key.

   Two mechanics to handle up front, or they cost a debugging cycle each: `_audio_sample_rate`
   is set in `start()`, which a direct `run_tts` call skips, so set it on the instance (the
   source document's snippet does exactly this) or `audio_setting.sample_rate` asserts as `0`;
   and `run_tts` is wrapped in `@traced_tts`, so confirm that decorator is inert with no
   tracing configured before building assertions on top of it.
1b. **A5 regression test.** Feed the stub session an HTTP-200 body of
   `{"base_resp":{"status_code":2013,"status_msg":"..."}}` with no `data:` block, and assert
   `run_tts` yields an `ErrorFrame` mentioning the status — not an empty generator. This is
   the test that would have caught the defect the review found.
2. **GroupId present** still produces `?GroupId=...`.
3. **`parse_pronunciation_dict`**: full-width `／` normalised; blank lines dropped silently; a line with no separator returned as rejected, not dropped.
4. **`normalize_language_boost`**: `japanese` → `Japanese`; `JAPANESE` → `Japanese`; an unknown token passes through unchanged.
5. **Config defaults**: `group_id` is not required; the two new fields default to `""`.
6. **Validator**: mainland `base_url` without `group_id` still fails; international without it passes; a malformed dictionary line fails and the message names it; `base_resp.status_code` `0` → valid, `1004` → `ValueError`, an unknown code → accepted.

Run inside the image (no host venv):

```bash
docker run --rm -u root -v "$PWD/api/tests:/app/api/tests:ro" \
  -e DATABASE_URL=... -e REDIS_URL=... -e OSS_JWT_SECRET=test -e ENVIRONMENT=test \
  shuwa/dograh-api:latest sh -c "/opt/venv/bin/pip install -q pytest pytest-asyncio; \
  /opt/venv/bin/python -m pytest api/tests/test_minimax_service_factory.py -q"
```

## Phase D — publish the submodule

Only after Phase C passes:

1. `git -C pipecat add -A && git -C pipecat commit` — one commit, message describing the three capabilities.
2. `git -C pipecat push origin shuwa/minimax-japanese` — the push URL is already the fork; the branch must exist there so the commit cannot be garbage-collected.
3. In `dograh-shuwa`: set `.gitmodules` `url = git@github.com:deepera/pipecat.git`, add `branch = shuwa/minimax-japanese`, then `git submodule sync`. The `branch` key records provenance only — **the recorded commit is authoritative**, and `git submodule update --remote` (which would move the pin to the branch tip) is not part of any workflow here.
4. **`AGENTS.md`** — extend *The `pipecat` submodule*: the URL now points at a **private** fork over SSH, so cloning `dograh-shuwa` (or the workspace, which reaches pipecat through it) requires access to `deepera/pipecat` and an SSH key, where `dograh-hq` was public HTTPS.
5. Commit the new pin together with `.gitmodules` and `AGENTS.md`.

## Phase E — build, deploy, verify

```bash
cd ../deploy/shuwa && make build      # check-src refuses if the checkout and the pin disagree
```

Then the acceptance list in the requirements §7. Steps 1–2 and 4 (registration, payload,
malformed input) are automated or CLI. Steps 3, 5–7 need a workflow on MiniMax TTS:

- Duplicate an existing agent as in Round 0002 (`POST /api/v1/workflow/{id}/duplicate`), and point only its TTS at MiniMax — the live agents stay on `azure_speech`.
- **§7.5 is a listening test and cannot be automated.** Output is non-deterministic and the API accepts a bad dictionary entry as readily as a good one, so no hash, byte count or duration distinguishes "the dictionary worked" from "it was ignored". Read the synthesis logs alongside it (A5) to separate a *rejected* request from an accepted one that changed nothing.

## Rollback

Each phase reverts independently. Phase D is the only one with an external effect: if the
approach is abandoned after it, revert `.gitmodules` to `dograh-hq`, re-pin `2b2b9d52`, and
leave the fork branch in place — it costs nothing and keeps the history. Nothing here changes
data or configuration for existing workflows: `group_id` becoming optional widens a schema,
so saved MiniMax configurations keep validating.

## Watch-outs

- **`language_boost` does not collide with pipecat's own derivation.** `tts.py:266-270` maps `params.language` onto `language_boost`, which looks like a conflict with B3 — it is not: that mapping sits inside `if params is not None:` **and** `if not settings:`, and Dograh passes `settings=`. Our value is authoritative. Recorded because the two settings paths in that file are easy to confuse.
- **`speed` is passed but `vol`/`pitch` are not** in the current factory branch; leave that alone. It is unrelated to this round and changing it would move audio output for existing users.
- **The `text_filters` and `silence_time_s` arguments** at `:830-832` must survive the edit — they are what strips function-call XML from spoken text.
- **`_check_minimax_api_key` now costs a synthesis per save.** It is a few characters, but it is a billable call: keep the probe text to one character, do not retry, and give it an explicit short timeout (the neighbouring validators use `timeout=10.0`) so a save fails fast rather than hanging on MiniMax.
- **Generated UI types** (`ui/src/client/types.gen.ts`) will not know the two new fields. Nothing at runtime depends on them — the form is schema-driven — so regeneration is optional, exactly as in Round 0002.
