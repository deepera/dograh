# Review — Requirements for Anthropic LLM support

Reviewing `agent/plans/2026-08-07/Round-0002/00-requirements-anthropic-llm.md` against the
stated goal of **general** Anthropic support in Dograh, rather than the narrower "make two
Claude models selectable" the source document describes.

**Verdict:** the plumbing requirements (R7.1–R7.6) are accurate and can be implemented as
written. The *functional* requirements are under-scoped for the stated goal in three ways:
they cover one model tier ladder incompletely, one execution path out of five, and none of
the Anthropic-specific request-shape constraints that decide whether a voice call survives
an interruption. Issues 1–3 should be resolved before implementation starts; 4–8 need a
recorded decision; 9–11 are notes.

## Strengths

- Retiring the pipecat patch (R7.5) is the most valuable finding and is correctly argued from the commits in the pinned submodule, not from the source's assertion. It removes the only change that would have forced a private pipecat fork.
- The SSRF guard on `base_url`, the `service_config` pass-through in the validator, and the extras-vs-`pip install` correction are all real defects in the source, caught by reading the current code rather than trusting the 1.42 anchors.
- Requirements are numbered and anchored to file:line, and the acceptance section is executable rather than aspirational.

## Issues

### 1. The model list omits the tier that matters most for voice — **high**

R2 fixes the dropdown to `claude-opus-5` and `claude-haiku-4-5`, inherited from the source
whose author never tested Sonnet. For voice agents the ladder is the whole point:

| Tier | Role in a voice deployment |
|---|---|
| Haiku | lowest latency and cost — the workhorse for scripted, high-volume flows |
| Sonnet | the balance point: near-Opus instruction-following at materially lower latency/cost |
| Opus | reserved for flows with hard reasoning or long, subtle prompts |

Omitting Sonnet leaves a gap exactly where most production traffic belongs — and pipecat's
own default model for this service is a Sonnet (`services/anthropic/llm.py:198`), which is
what an operator gets if the model field is ever left unset.

Two further points the requirement should settle:

- **Aliases vs dated snapshots.** `claude-haiku-4-5` is an alias that follows the latest snapshot; a dated id pins behaviour. A voice workflow tuned against one snapshot can shift when an alias moves. Offer aliases in the dropdown for convenience, and state that a production workflow should pin a snapshot.
- **Verify the ids at implementation time** against the account's `GET /v1/models` rather than transcribing them from the source; §6.3 already flags this, but it should gate R2, not sit in open questions.

`allow_custom_input` means none of this is a hard constraint on users — it is a default and
a documentation obligation.

### 2. Only one of five execution paths is in scope — **high**

The requirements read as if the LLM configuration drives the voice conversation alone. It
also drives, through the same `create_llm_service*` factory:

| Path | Anchor |
|---|---|
| variable extraction (live) | `api/services/pipecat/run_pipeline.py:706` |
| variable extraction (text chat) | `api/services/workflow/text_chat_runner.py:493` |
| voicemail detection | `api/services/pipecat/run_pipeline.py:991`, `:998` |
| QA analysis | `api/services/workflow/qa/llm_config.py` |
| text chat | `api/services/workflow/text_chat_runner.py` |

Switching an organization to Anthropic switches all of them. Each builds its own message
list, and none of them uses `response_format` or a JSON-schema tool — extraction and QA
depend on prompt-shaped JSON. Claude models are more prone than GPT to wrapping JSON in a
preamble or a fenced block unless the prompt forbids it, so these can degrade silently:
extraction returns nothing, QA scores go blank, and no error is raised.

**Refinement:** add a functional requirement that the configured Anthropic model works for
variable extraction, voicemail detection and QA, and add each to acceptance — a call that
extracts at least one variable, and a QA run that produces a populated report.

### 3. Function-call acceptance does not cover interruption — **high**

R4 requires function calling to work; §7.3 tests it in a clean turn. The Anthropic-specific
risk is the *unclean* turn: every `tool_use` block must be answered by a matching
`tool_result` in the following turn, and the API rejects a context where one is orphaned.
A barge-in that cancels an in-flight function call is the ordinary case in a voice agent,
not an edge case, and it is the most likely way this integration fails in production.

**Refinement:** extend acceptance — interrupt the bot while a function call is in flight,
then continue the conversation and confirm the next turn is accepted and the workflow still
transitions.

### 4. First message role — **medium**

Anthropic takes the system prompt as a top-level `system` field (the adapter extracts it at
`anthropic_adapter.py:167`) and is strict that the conversation itself begins with a `user`
message. Outbound Dograh flows open with a bot greeting, so the first context item can be
an assistant message. pipecat guards the *tail* of the list
(`_ensure_last_message_is_user`, `:226`) but nothing guards the head.

I could not confirm from the code alone whether a greeting-first context reaches Anthropic
with a leading assistant message, so treat this as a test, not a defect: run one
**outbound / greeting-first** workflow as part of acceptance. If it fails it is a pipecat
fix, and its cost lands back on R7.5's argument about forking.

### 5. `max_tokens` is unstated — **medium**

Unlike OpenAI, Anthropic *requires* `max_tokens` on every request. pipecat supplies 4096
(`llm.py:198`), which is ample for conversational turns, so nothing must change — but the
requirement should say so, because the failure mode is a reply truncated mid-sentence in a
live call, which is indistinguishable from a hang to the caller. State the default and
decide explicitly whether to expose the field.

### 6. Prompt caching is off, and this workload is what it exists for — **medium**

`enable_prompt_caching=False` by default (`llm.py:202`). Dograh resends a large workflow
system prompt on every turn of every call; Anthropic's prompt caching is the single largest
lever on both time-to-first-token and cost for exactly this shape of traffic, and pipecat
already implements the cache-control markers (`anthropic_adapter.py:413`).

Leaving it out of the first round is defensible, but it should be a recorded decision with
a follow-up, and the requirement should note the coupling: enabling caching changes the
usage record shape (cache-write and cache-read input tokens are billed differently from
ordinary input tokens), so §6.1's accounting question must be settled first or costs will
be misreported.

### 7. Validator behaviour against a gateway is undefined — **medium**

R3 validates with `GET /v1/models`; R5 allows `base_url` to point at an
Anthropic-compatible gateway. Many gateways implement `/v1/messages` and nothing else, so
the two requirements combine into a false "invalid key" on a working configuration. Decide
the intended behaviour — a minimal `/v1/messages` probe as fallback, or accepting a
non-404 response from a non-default `base_url` — and write it down.

### 8. Overload and rate-limit handling — **medium**

429 (rate limit) and 529 (overloaded) are ordinary Anthropic responses under load.
`retry_on_timeout=True` (R7.2) covers timeouts only. Confirm what the service does with
these, and that they surface as `ErrorSource.LLM` with a sensible owner rather than as an
unclassified failure. This is verification, not necessarily code.

### 9. Temperature range differs — **low**

Anthropic accepts 0.0–1.0; OpenAI accepts 0.0–2.0 (pipecat encodes the Anthropic bound at
`llm.py:152`). The proposed config class exposes no temperature, so this is only a note for
whoever adds one later.

### 10. Overlap with AWS Bedrock — **low**

`us.anthropic.claude-*` models are already reachable through the existing AWS Bedrock
provider (`registry.py:395`). Two routes to Claude will confuse operators. One line in the
requirement is enough: native Anthropic for the newest models, caching and the simplest
setup; Bedrock when billing or network egress must stay inside AWS.

### 11. Extended thinking default — **low**

§5 puts thinking out of scope, which is right for voice — it trades latency for reasoning
depth, and latency is the constraint. Worth stating as a verified fact rather than an
omission: pipecat leaves `thinking` unset (`llm.py:210`), so the parameter is not sent and
the API default (disabled) applies. Recording it prevents a future model default from
quietly turning it on. If it is ever exposed, note that `budget_tokens` has a 1024 minimum
and must fit inside `max_tokens`.

## Design consideration: what "general support" should mean

The source treats Anthropic as a fixed pair of model ids. For general support the useful
framing is a **capability surface**, because it is what decides where model-conditional
code will be needed later:

| Capability | Status for this round |
|---|---|
| Streaming chat + function calling | required (R4) |
| System prompt as top-level field | handled by the adapter; verify with issue 4 |
| Extended thinking | available on the model family, deliberately unused (issue 11) |
| Prompt caching | available, off, follow-up (issue 6) |
| Vision / documents | not used by Dograh |

Note the contrast with Round 0001's OpenAI work, which needed a `"gpt-5" in model`
capability gate for `reasoning_effort`. Anthropic needs no such gate *because* thinking and
caching are left at defaults — that is the reason the config class stays small, and it is
worth saying so in the requirement rather than leaving the asymmetry unexplained.

## Suggested requirement edits

| Issue | Edit |
|---|---|
| 1 | R2: add a Sonnet tier; state the alias-vs-snapshot policy; move id verification from §6.3 into R2 as a gate. |
| 2 | New R: the configured Anthropic model serves variable extraction, voicemail detection, QA and text chat. Add all four to §7. |
| 3 | §7.3: add an interrupt-during-function-call step. |
| 4 | §7: add an outbound / greeting-first workflow. |
| 5 | R7.2: state the inherited `max_tokens=4096` and whether it is exposed. |
| 6 | §5: record prompt caching as a deliberate deferral, coupled to §6.1. |
| 7 | R3/R5: define validator behaviour when `base_url` is non-default. |
| 8 | §7: verify 429/529 classification. |
| 9–11 | Notes in §5/§6 as described. |

---

## Response (plan updated)

All eleven issues accepted; the plan was updated rather than argued with. Numbering note:
the implementation requirements are now **I1–I6**, formerly R7.1–R7.6, mapping one-to-one —
the change frees R7 for a functional requirement (issue 2). Citations above translate
directly.

| Issue | Resolution in the plan |
|---|---|
| 1 — Sonnet / model ladder | New §2.1 defines the Opus/Sonnet/Haiku ladder and its role in a voice deployment. The default stays `claude-opus-5` (the requester's tested and specified choice) with a documented expectation that volume moves down the ladder; alias-vs-snapshot policy stated; id verification against `GET /v1/models` promoted from an open question to a gate on R2. |
| 2 — Only one execution path | New **R7** plus §2.3, listing all five paths with anchors and naming the silent failure (well-formed prose where JSON was expected). Prompt tightening for Claude is explicitly in scope for the round. |
| 3 — Interruption + tool_use pairing | R4 extended to name the case; new acceptance step §7.4 with the reasoning for why it is the ordinary case, not an edge case. |
| 4 — First message role | New acceptance step §7.5, framed as a test rather than a defect, and tied back to I5's forking argument since a failure would be a pipecat fix. |
| 5 — `max_tokens` | Stated in I2: inherited 4096, not exposed, with the reason it is called out (a truncated reply is indistinguishable from a hang to a caller). |
| 6 — Prompt caching | Recorded in the new §5 capability table as a deliberate deferral with a follow-up, coupled to §6.1 — enabling it changes the usage record shape. |
| 7 — Validator vs gateway | New §2.2 defines the full response policy: 200 valid; 401/403 hard error; anything else on a **non-default** `base_url` accepted rather than failing a working setup; connection failure always hard. I3 now implements that policy. |
| 8 — 429 / 529 | Promoted to open question §6.2 with the verification-first framing. |
| 9 — Temperature range | Noted in the §5 capability table for whoever exposes it. |
| 10 — Bedrock overlap | Documented in §5: native Anthropic for newest models, caching and simplest setup; Bedrock when billing or egress must stay in AWS. |
| 11 — Extended thinking default | Recorded in §5 as a verified fact (pipecat leaves `thinking` unset, so the API default applies) rather than an omission, with the `budget_tokens` constraints noted for later. |

The review's design-consideration framing was adopted directly: §5 is now a capability
table, and it carries the argument that Anthropic needs no capability gate *because*
thinking and caching stay at their defaults — the asymmetry with Round 0001's
`"gpt-5" in model` gate is stated rather than left implicit.

Acceptance grew from 4 steps to 8: per-tier calls, interruption during a function call, a
greeting-first workflow, the four non-conversation paths, and the usage record.

No open disagreements. The requirements are ready to implement against, with three
questions (§6) that are verification tasks during implementation rather than blockers.

---

## Second review — after the live API-key test (2026-08-07)

Reviewing the plan as revised with the measured results. The evidence work is the strongest
part: the ladder, the thinking defaults and the model catalogue are now measurements rather
than assumptions, and §2.4 corrects a claim the plan previously asserted as fact. What
follows concerns how the new requirement is *specified*, not whether it is right.

**Verdict:** implementable. Issue 12 should be resolved before implementation — it is the
difference between a degraded call and a dead one. 13–17 are refinements.

### 12. The thinking gate is a deny-list, and its failure mode is a dead call — **high**

I2 says to send `thinking: {"type": "disabled"}` "unless the model is known to reject it".
That is a deny-list keyed on `claude-fable-5`, and `allow_custom_input` means the model
field accepts anything an operator types — including models Anthropic has not released yet.

Consider the next model that behaves like Fable. The deny-list does not know about it, so
Dograh sends `disabled`, and the API returns **HTTP 400 on every request**. In a voice agent
that is not a degradation, it is a call that never speaks. The opposite error — failing to
disable thinking on a model that supports it — costs ~2.7s per turn, which is bad but
recoverable and visible in metrics.

**Refinement:** invert it. Send `disabled` only for models *known to accept it* (the offered
ladder plus the 4.x family, all verified in §2.4), and omit the parameter for anything
unrecognised. An unknown model then degrades to "might think" rather than "cannot answer",
and the gate fails in the direction that keeps calls alive.

### 13. Disabling thinking is global, but it is a voice decision — **medium**

R7 established that one configuration drives voice, variable extraction, voicemail
detection, QA analysis and text chat. §2.4's requirement applies to all of them, and the
justification given is entirely about time-to-first-token — which matters only for the voice
path. QA analysis is a batch job where thinking would plausibly *improve* the result at no
user-visible cost.

The plan should not necessarily change behaviour here — one setting is simpler, and mixed
settings mean mixed prompt caching — but it should record that the trade is being made
knowingly. `create_llm_service` already threads `usage_context` (`service_factory.py:1293`),
so a future per-context override has an obvious home; saying so costs one sentence and saves
the next reader the archaeology.

### 14. Acceptance step 5 asserts a latency band that may not be observable — **medium**

It requires "first-response latency in the ~1.4s band rather than ~4s". That number was
measured with a bare HTTP client against the API. In a call, what is observable is the
end-to-end gap between the caller stopping and the agent speaking, which folds in STT
finalisation, the LLM, and TTS — the LLM's TTFT is not separable without instrumentation the
step does not name.

**Refinement:** keep `thinking_tokens == 0` as the pass/fail gate — it is crisp, observable
in the usage record, and it is the actual requirement. Demote the latency figure to an
observation, or name where TTFT is read from (pipecat metrics / the run's TTFB logging).

### 15. The default model is now coupled to a mechanism that can silently regress — **medium**

§2.1 keeps `claude-opus-5` as the default and calls it "defensible at 1.40s **once §2.4 is
implemented**". That is a conditional default: if the thinking setting ever stops reaching
the wire — a pipecat bump changing `assert_given` handling, a settings-merge change, a
refactor — the shipped default silently becomes a 4-second agent, and nothing fails loudly.

Haiku at 0.95s carries no such coupling. Keeping Opus 5 is a legitimate quality-first choice
and it is what the requester asked for, but the coupling deserves a safeguard rather than a
sentence: see issue 16.

### 16. Nothing pins the thinking parameter against regression — **medium**

I2 says "verify it reaches the wire", which is a one-time manual act. Every reason this
requirement exists — a default that flipped between model generations, a pipecat sentinel
that omits unset fields — is a reason it can silently revert on the next submodule bump.

**Refinement:** require a test that asserts the constructed service emits
`thinking: {"type": "disabled"}` in its request body for an offered model, and omits it for
`claude-fable-5`. This is the cheapest possible guard on the plan's most expensive finding,
and it converts issue 15's coupling from invisible to caught-in-CI.

### 17. The measurements have no stated conditions — **low**

§2.1 and §2.4 give numbers without recording how they were produced: sample count, prompt
size, client, host and date. Four samples from one host on one afternoon is enough to act on
and not enough to treat as a benchmark — and without the conditions, a future reader cannot
tell whether a slower number means a regression or a different setup. One footnote fixes it.

### Also checked, no issue

- The Fable exclusion is consistent: §2.1 does not offer it, and acceptance step 5 exercises the hand-typed case.
- §6.1's note that `output_tokens_details` is absent on Haiku is the right catch. Worth converting from prose into a concrete verification against `api/services/integrations/paygent/collector.py`, which reads thinking-token fields, but its lookups appear to use `.get` fallbacks, so this is a check rather than a suspected defect.
- The gateway findings are correctly kept out of the plan and pointed at `docs/shuwa/llm-providers/nownextai/00-initial-test.md`.
- §5's revised framing — Anthropic needs a capability gate too, to suppress rather than enable — is a better statement of the asymmetry than the original claim it replaces.

### Response to the second review (plan updated)

All six issues accepted.

| Issue | Resolution in the plan |
|---|---|
| 12 — deny-list vs allow-list | I2 inverted: send `thinking.disabled` **only** to models known to accept it, omit for anything unrecognised. The reasoning is recorded in the requirement itself — an unknown model must degrade to "might think" (~2.7s, visible in metrics) and never to HTTP 400, which in a voice agent is a call that never speaks. |
| 13 — global setting, voice-only justification | §2.4 now states the trade explicitly, with the two reasons for keeping one setting (simplicity, and not fragmenting prompt caching later) and the note that `usage_context` (`service_factory.py:1293`) is where a per-context override would go. |
| 14 — unobservable latency assertion | Acceptance step 5 split: `thinking_tokens == 0` and the Fable no-400 are the pass/fail gates; responsiveness is an observation to compare against pipecat's TTFB metrics, not a stopwatch on the call. |
| 15 — conditional default | §2.1 now names the coupling — a default that silently becomes a 4-second agent if the mechanism regresses — keeps Opus 5 as the requester's quality-first choice, and points at the I2 test as the safeguard that makes it safe. |
| 16 — no regression pin | I2 requires a test asserting the emitted request body carries `thinking.disabled` for an offered model and omits it for `claude-fable-5`. |
| 17 — measurement conditions | Footnote added to §2.4 covering both it and §2.1: host, date, sample count, prompt size, `max_tokens` — with the explicit caveat that it is enough to decide with and is not a benchmark. |

The `output_tokens_details` note in §6.1 was also sharpened from prose into a concrete check
against `api/services/integrations/paygent/collector.py:269-277`.

**Status: locked down.** Two open questions remain (§6.1 usage accounting, §6.2 429/529
handling); both are verification tasks during implementation, not design gaps. The plan is
ready to implement against.
