# Review — Requirements for MiniMax TTS (Japanese)

Reviewing `agent/plans/2026-08-07/Round-0003/00-requirements-minimax.md`.

**Verdict:** the analysis is sound and the design decision in §3 is the right one, argued from
the code rather than from the source document. The gaps are all on the same theme: **this
round removes the last save-time guard on MiniMax and pushes every remaining failure into the
middle of a live call**, where a TTS error means the agent simply goes silent. Issues 1 and 2
should be settled before implementation; 3–5 are refinements; 6–8 are logistics that will
otherwise surface at the worst moment.

## Issues

### 1. Relaxing the `group_id` check leaves MiniMax with **no** save-time validation — **high**

`_check_minimax_api_key` (`check_validity.py:547`) is `return True` — a stub. The `group_id`
test at `:195-206` is therefore the *only* thing standing between a MiniMax TTS
configuration and a successful save, and I3.3 relaxes it to mainland endpoints only.

After this round, an international MiniMax configuration with a wrong API key, a typo'd
`base_url`, or an invalid voice id saves cleanly and fails on the first synthesis of a live
call. The caller hears nothing — a TTS failure mid-call is indistinguishable from a hang, and
this is precisely the failure class Round 0002 spent its effort avoiding on the LLM side.

**Refinement:** either implement a real `_check_minimax_api_key` (a one-character synthesis
against the configured `base_url` is cheap and exercises key, endpoint and voice together),
or state explicitly in §5 that MiniMax is knowingly unvalidated at save time and why. The
former is a small addition to a round that is already touching this file.

### 2. `language_boost` case sensitivity is an avoidable call-time failure — **high**

§2.1 records the finding precisely: `"Japanese"` works, `"japanese"` returns `invalid
params`. §5 then declines server-side enum validation, with a good reason — MiniMax's
accepted set changes faster than our releases.

But the consequence is that the single most likely operator error (wrong case, from a
free-text field whose examples are capitalised) produces a **call-time** synthesis failure
rather than a save-time message. The reasoning against a strict enum does not argue against
correcting a case mismatch.

**Refinement:** normalise in the factory — if the configured value matches a known token
case-insensitively, send the canonical casing; otherwise pass it through untouched. That
fixes the common typo, leaves unknown/new values working, and adds no coupling to MiniMax's
catalogue.

### 3. Silently dropped dictionary lines reproduce the exact failure §2.1 warns about — **medium**

I3.2 specifies "keep lines containing `/`, drop blanks" — with no feedback for a line that
is dropped. §2.1 already documents that a badly-formed dictionary entry makes an operator
"wrongly conclude the feature is broken"; silent dropping engineers that same conclusion for
a different cause.

Two concrete cases: a Japanese IME produces the **full-width** solidus `／`, which is not
`/`; and an operator may reasonably reach for `:` or `=` as a separator.

**Refinement:** accept `／` as an equivalent separator, and surface dropped lines — a log
line at minimum, ideally a save-time validation message naming the offending line. Silent
tolerance is the wrong default for a field whose whole purpose is that the operator can hear
the difference.

### 4. I1 misses the explicit defaults block at `tts.py:236` — **medium**

`MiniMaxHttpTTSService.__init__` builds `default_settings = self.Settings(...)` enumerating
**every** field, `language_boost=None` among them. I1 adds `pronunciation_dict` to the
dataclass and to `run_tts`, but says nothing about this block, so the new field's effective
default becomes the `NOT_GIVEN` sentinel rather than `None`.

It works as specified, because I1.2's guard is `isinstance(list)`. It is nonetheless a break
from the file's own pattern, and it leaves a trap: if that guard is ever simplified to `is
not None` — which is exactly what the adjacent `language_boost` line does — the sentinel
starts leaking into the JSON payload.

**Refinement:** add `pronunciation_dict=None` to the defaults block, and keep the
`isinstance` guard.

### 5. Acceptance cannot distinguish "wrong payload shape" from "no audible change" — **medium**

Step 2 asserts our request body; step 4 is a listening test. But `pronunciation_dict:
{"tone": [...]}` is verified only by the source author's testing, not against MiniMax's API
documentation. If the shape is wrong, step 2 passes (we sent what we intended) and step 4
fails as "sounds the same" — with no signal pointing at the payload.

**Refinement:** in the first real synthesis, capture MiniMax's HTTP status and response body.
A rejected shape returns `invalid params` and names itself; that turns an ambiguous listening
result into a diagnosis. pipecat currently yields only `ErrorFrame(error=f"MiniMax TTS error:
HTTP {status}")` (`tts.py:~403`), which discards the body — worth logging the body while the
submodule is open anyway.

### 6. Switching `.gitmodules` to the fork changes **who can clone this repository** — **medium**

I4.3 switches the submodule URL from `https://github.com/dograh-hq/pipecat.git` to
`git@github.com:deepera/pipecat.git`. That is not just a redirect: it moves the submodule
from **public HTTPS** to **private SSH**.

Anyone cloning `dograh-shuwa` — or the workspace superproject, which reaches pipecat through
it — will need a GitHub account with access to `deepera/pipecat` and a working SSH key.
Today `git clone --recurse-submodules` works for anyone. This is a real change in the
project's access surface and deserves a sentence in `AGENTS.md`, not a silent flip.

Also: `.gitmodules` records no `branch` for pipecat. Since I4.1 commits on a branch off the
pinned commit, that branch must **exist on the fork** — a commit pushed without a ref can be
garbage-collected, taking the pin with it.

### 7. Acceptance 3–5 have an unscheduled prerequisite — **low**

Steps 3–5 need working MiniMax credentials *and* a workflow configured to use MiniMax TTS.
The live deployment uses `azure_speech` throughout, and §1 defers the key to "the requester".
If the key is not available when the code lands, I1–I4 can complete while R2 and R3 remain
unverified — the round would look done and prove nothing about the problem that started it.
Name it as a prerequisite with an owner, alongside open question 6.2 (whether
`speech-2.8-turbo` supports the dictionary at all).

### 8. First verification build must follow the pipecat commit — **low**

`check-src` (in `deploy/shuwa/Makefile`) *warns* on uncommitted submodule changes rather than
failing, so during development the image will happily bake in uncommitted pipecat edits. That
is convenient for iteration and misleading for verification: the acceptance run must happen
on an image built from a committed, pushed pipecat SHA, or "it worked" refers to code no
recorded revision contains. Worth one line in I4.

## Also checked, no issue

- **`language_boost` needs no pipecat change.** The plan checked and found it already supported (`tts.py:113`, sent at `:395`), correctly reducing the source's three pipecat edits to two. This is the kind of check Round 0002 established, and it paid off again.
- **The subclass rejection is well argued.** `run_tts` really does build and post in one method with no seam; the ~70-line duplication estimate is accurate, and the session-wrapping alternative would indeed hide a protocol change in a lifecycle class.
- **The second `group_id` check** (`check_validity.py:195-206`) is correctly identified as an independent gate that the registry change alone would not clear.
- **`multiline` support was verified, not assumed** (`ServiceConfigurationForm.tsx:834` renders a `Textarea`).
- **MiniMax LLM is correctly out of scope** and the `hasattr(service_config, "group_id")` guard means the relaxed check cannot affect it.
- **Proposing both changes upstream** is the right long-term move, and the plan is honest that it does not depend on upstream accepting them.

---

## Response (plan updated)

All eight issues accepted.

| Issue | Resolution in the plan |
|---|---|
| 1 — no save-time validation left | New **R5**: a MiniMax configuration is checked when saved, not first heard. New **I3.6** implements `_check_minimax_api_key` as a minimal synthesis against the configured `base_url` and voice, so one probe covers key, endpoint and voice. Two properties are specified: parse `base_resp` rather than the HTTP status (MiniMax reports failures inside a 200 — the same trap the Anthropic validator hit with a gateway in Round 0002), and reject only what is clearly the caller's fault, accepting quota/transient/unknown codes with a log rather than blocking a save. |
| 2 — `language_boost` casing | New **I3.4**: correct the casing of values we recognise, pass unknown ones through. §5 rewritten to say the refusal covers a closed *enum*, not a *casing fix* — declining to constrain the set is not a reason to let a known-good value fail over capitalisation. |
| 3 — silently dropped dictionary lines | **I3.2** now accepts the full-width `／` (what a Japanese IME produces) and normalises it; **I3.3** requires malformed lines to be reported — a save-time message naming the line, plus a synthesis-time log — rather than dropped. |
| 4 — `tts.py:236` defaults block | New **I1.2**: add `pronunciation_dict=None` there, keeping the `isinstance` guard, with the trap spelled out (a later simplification to `is not None` would leak the sentinel into the payload). |
| 5 — payload shape vs inaudible change | New **I1.5**: log MiniMax's response body on a failed synthesis, which the error path currently discards. Acceptance §7.5 now requires reading those logs alongside the listening test. |
| 6 — public HTTPS → private SSH | **I4** expanded: commit on a named branch (a ref-less commit can be GC'd, taking the pin with it), add a `branch` key to `.gitmodules`, and record the access change in `AGENTS.md` **as part of** the flip — anyone cloning `dograh-shuwa` or the workspace will need access to the fork and an SSH key. |
| 7 — unscheduled prerequisite | New **Prerequisite** subsection in §6: the key and a MiniMax-configured workflow must be confirmed available before starting, or I1–I4 land complete while R2/R3 stay unverified. Tied to open question 2 (`speech-2.8-turbo`). |
| 8 — build ordering | **I4.5**: `check-src` only warns on uncommitted submodule changes, so iterating is fine but the acceptance run must use an image built after the fork push. |

One open question was added rather than answered: MiniMax's error semantics (**§6.4**) come
from the source author's report, not our own testing, and I3.6's reject/accept split depends
on them. Confirm against a live key while implementing.

Acceptance grew from 5 steps to 7: a rejected-key save, a malformed-dictionary save, the
full-width separator, and the casing correction are now exercised explicitly.

**Status: ready to implement, gated on the prerequisite.** The only thing that can invalidate
the design is MiniMax rejecting the `pronunciation_dict` shape, which §7.5 is now built to
detect rather than mistake for a null result.
