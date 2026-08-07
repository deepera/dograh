# Round 0003: Add support for MiniMax models

## User Prompts

### Review and refine the requirements file

The requirements described in the `tmp/issue-b.md` file. It is written in Chinese. Please review the requirements and rewrite it in English. Since we will directly update the codebase rather than making patches to the codebase, we need to completely rewrite the requirements file. The output file will be named `00-requirements-minimax.md` under the subpath for this round under `agent/plans`. Note that the MiniMax models are for TTS, not for LLM.

Once you have rewritten the requirements file, review it and update the requirements in response to the review.

### Test API Key for MiniMax TTS models

Before we write the impletation plan, we need to test whether we can use the following API keys for MiniMax TTS models:

```
sk-api-Sg1HxuXkWr4hOUnOLryFudVDP-QHccW-21-BUecMfUD36TfhiLyeZxbGJwSe0haquJnG7hypOR9CwEPtcmYxTzW223i5o4nq6WELGbQy2Ei_jp7iQgJtey0
```

Test the API key by sending a test request to the API. If successful, further test if it can support our usage in voice agents.

Update the plan in response to the test results.

### Write the implementation plan

Write the implementation plan in the subpath for this round under `agent/plans`, review it and write your review in the subpath for this round under `agent/reviews`, and update the plan in response to the review.

### Implement the plan and test the implementation

Implement the plan and test the implementation by a real voice agent. Copy the voice agent with ID 2, set the TTS model to MiniMax TTS models, and test the voice agent with no more than 120 seconds of conversation. The purpose is to verify if the MiniMax TTS models can also work in voice agents. After the test, do not delete the voice agent. I will test the voice agent later.

### Commit the round

commit the round

## Summary

**Requirements.** `tmp/issue-b.md` (Dograh 1.42) held up in outline: three capabilities are
genuinely missing. Two corrections came from reading the current tree — `language_boost` is
**already** supported by the pinned pipecat, so only two of the source's three pipecat edits
were needed; and `check_validity.py:195` carries a second, independent `group_id` check that
the registry change alone would not clear.

The design decision was where the pipecat changes live. The source ships a `_patches/` file
copied over `site-packages` in the Dockerfile; that was rejected because the patched file is
invisible to the submodule, so nothing records which revision it was cut from. Overriding in
Dograh's existing `MiniMaxOwnedSessionTTSService` subclass was rejected too: `run_tts` builds
the payload and posts it in one method with no seam, so it would mean duplicating ~70 lines
including the streaming loop. The submodule is edited directly, which is what the
`deepera/pipecat` fork set up at the end of Round 0002 exists for.

**API testing settled every open assumption.** The `{"tone": [...]}` payload shape the round
rests on is correct (a bare list returns `2013 Mismatch type`); `?GroupId=` really does return
`1004 token not match group` on the international endpoint; `"japanese"` really is rejected
where `"Japanese"` is accepted. Two findings the source does not mention changed the plan:
output is **non-deterministic**, so no hash or duration comparison can substitute for
listening; and the API **accepts kana replacements it then reads wrongly**, so nothing but the
field description and the operator's ears catches a bad entry.

**The review found the round's most important defect.** The error-handling change as drafted
added the response body to the `status != 200` branch — a branch that never fires. A rejected
synthesis returns **HTTP 200** with `base_resp` and no `data:` blocks, which the parsing loop
skips over entirely: no audio, no ErrorFrame, and an agent that silently stops speaking. Both
misconfigurations this round makes possible would have failed that way. Detecting it is now
the most valuable line of code in the change, with a regression test behind it.

**Verified by a real 99s call** on workflow 10 (duplicate of 2, TTS swapped to MiniMax,
LLM/STT untouched). The agent was configured with `language_boost: "japanese"` and a
full-width `／` separator on purpose, so a live call exercised both normalisation paths rather
than only the tests; both were corrected on the way to the wire, and the request went to
`api.minimax.io/v1/t2a_v2` with no `?GroupId=`. Run 184 shows
`MiniMaxOwnedSessionTTSService#0|||speech-2.8-hd`.

**Phase D is not done.** The pipecat commit exists only locally, on `shuwa/minimax-japanese`;
pushing it to the fork and repointing `.gitmodules` is an outward action left for the
maintainer, and it changes cloning from public HTTPS to private SSH. Until then this
repository still pins upstream `2b2b9d52`, which does not contain the changes — so a fresh
clone builds an image without them, while the running deployment has them.
