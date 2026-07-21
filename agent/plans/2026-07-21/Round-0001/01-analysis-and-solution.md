# Root-cause analysis and solution — configurable `reasoning_effort` (Round 0001)

Companion to `00-how-to-reproduce-bug.md`.

**Status:** Implemented (rev 3). Rev 2 incorporated the review
(`agent/reviews/2026-07-21/Round-0001/01-analysis-and-solution-review.md`) — [Medium]
direct-caller finding in §4.4/§6, [Low] items in §3/§4.3/§6/§7. Rev 3 records an
implementation finding (§8): the `reasoning_effort` default was changed from `low` to
`auto` after testing revealed a tools-vs-reasoning constraint on gpt-5.4-mini.

## 1. Summary

A voice agent using `gpt-5.4-mini` fails every LLM turn with a 400
(`reasoning_effort` does not support `'minimal'`). The cause is a hard-coded
`reasoning_effort="minimal"` applied to any OpenAI model whose name contains
`"gpt-5"`. The fix removes the hard-code and makes `reasoning_effort` (and
`verbosity`) **user-configurable** from the Web UI's LLM model-configuration dialog,
with a safe default that works across the whole gpt-5.x family.

## 2. Root cause

`api/services/pipecat/service_factory.py`, `create_llm_service_from_provider`
(OpenAI branch, ~line 879):

```python
if provider == ServiceProviders.OPENAI.value:
    kwargs = {}
    if base_url:
        _validate_runtime_service_url(base_url, "base_url")
        kwargs["base_url"] = base_url
    if "gpt-5" in model:                                   # (1) crude substring gate
        return OpenAILLMService(
            api_key=api_key,
            settings=OpenAILLMSettings(
                model=model,
                extra={"reasoning_effort": "minimal", "verbosity": "low"},  # (2) hard-coded
            ),
            **kwargs,
        )
    return OpenAILLMService(
        api_key=api_key,
        settings=OpenAILLMSettings(model=model, temperature=0.1),
        **kwargs,
    )
```

- `(1)` `"gpt-5" in model` matches `gpt-5.4-mini`, so it takes the reasoning branch.
- `(2)` `extra` is merged verbatim into the OpenAI `chat/completions` request by
  pipecat (`pipecat/src/pipecat/services/openai/base_llm.py:366`,
  `params.update(self._settings.extra)`), so `reasoning_effort="minimal"` is sent.
- `gpt-5.4-mini` only accepts `none/low/medium/high/xhigh` → **400
  `unsupported_value`** → surfaced as the pipeline error.

`"minimal"` was valid for the original gpt-5 / gpt-5-mini models; the gpt-5.4 series
dropped `minimal` and added `none`/`xhigh`. The hard-code froze one generation's
option set. There is currently **no** `reasoning_effort` field in the config schema
or the UI — the value is invented at pipeline build time.

### Data flow (config → request)

```
UI dialog (schema-driven form)
  └─ PUT /api/v1/organizations/model-configurations/v2   (byok.pipeline.llm)
       └─ stored config → user_config.llm  (registry.py OpenAILLMService)
            └─ create_llm_service(user_config)            service_factory.py:1183
                 └─ create_llm_service_from_provider(...)  service_factory.py:849
                      └─ OpenAILLMSettings(extra={...})
                           └─ pipecat merges extra into chat/completions  base_llm.py:366
                                └─ OpenAI 400
```

## 3. Agreed design decisions

| Decision | Choice |
|---|---|
| Default when unset | `reasoning_effort="auto"` (omit), `verbosity="low"`. **Revised during implementation** — see §8. `low` was found to 400 on gpt-5.4-mini whenever the request carries function tools (all voice agents), so `auto` is the safe universal default. |
| `verbosity` | Also exposed as a configurable dropdown (same mechanism). |
| Dropdown values (reasoning_effort) | `auto`, `minimal`, `none`, `low`, `medium`, `high`, `xhigh` (`auto` = omit / let the model decide). |
| Dropdown values (verbosity) | `auto`, `low`, `medium`, `high`. |
| Scope | OpenAI provider only (`OpenAILLMService`). Azure OpenAI / OpenRouter / realtime configs are out of scope (see §7 future providers). |
| Gating | Only sent to **reasoning-capable** OpenAI models (keep the `"gpt-5" in model` heuristic as `_is_openai_reasoning_model`); ignored for e.g. `gpt-4.1`. |
| Validation | Pass-through: the UI dropdown constrains the choice to the known set, but the backend accepts any string and does **not** validate it (neither against the enum nor against the specific model — OpenAI's per-model matrix changes over time). A bad value stored via a direct API `PUT` surfaces as a 400 at call time, which is the accepted tradeoff. |
| Display labels | Committed (not optional): `auto` → "Auto (model default)", `none` → "None (no reasoning)" — the two are semantically distinct and must not read the same. |

Rationale for `auto`: reasoning models differ on which values they accept and on their
own defaults; `auto` sends nothing, so the model applies its default and can never
400 on an unsupported literal.

## 4. Implementation plan

### 4.1 Backend — config schema (`api/services/configuration/registry.py`)

Add two optional fields to `OpenAILLMService` (the `provider=openai` pipeline LLM
config, ~line 343). The form is schema-driven, so an `enum` in `json_schema_extra`
renders as a `Select` dropdown with no UI code:

```python
class OpenAILLMService(BaseLLMConfiguration):
    model_config = OPENAI_PROVIDER_MODEL_CONFIG
    provider: Literal[ServiceProviders.OPENAI] = ServiceProviders.OPENAI
    model: str = Field(
        default="gpt-4.1",
        description="OpenAI chat model to use.",
        json_schema_extra={"examples": OPENAI_MODELS, "allow_custom_input": True},
    )
    base_url: str = Field(
        default="https://api.openai.com/v1",
        description="Override only if using an OpenAI-compatible API (e.g. local LLM, proxy).",
    )
    # NEW
    reasoning_effort: str = Field(
        default="auto",   # revised from "low" — see §8
        description=(
            "Reasoning effort for OpenAI reasoning models (gpt-5.x). "
            "'auto' omits the parameter (model default); required because gpt-5.4-mini "
            "rejects a non-'none' reasoning_effort alongside function tools. "
            "Ignored for non-reasoning models."
        ),
        json_schema_extra={"enum": ["auto", "minimal", "none", "low", "medium", "high", "xhigh"]},
    )
    verbosity: str = Field(
        default="low",
        description=(
            "Output verbosity for OpenAI reasoning models (gpt-5.x). "
            "'auto' omits it. Ignored for non-reasoning models."
        ),
        json_schema_extra={"enum": ["auto", "low", "medium", "high"]},
    )
```

Notes:
- Field type is `str` (not `Literal`) so the backend stays pass-through; the `enum`
  metadata drives the dropdown but does not hard-reject future OpenAI values.
- Defaults (`"low"`) apply to every existing stored config automatically (the field
  is simply absent today), so no data migration is needed.

### 4.2 Backend — service factory (`api/services/pipecat/service_factory.py`)

Replace the hard-code with values threaded from the config, gated to reasoning models.

`create_llm_service` (~line 1183) — extract the new fields for OpenAI:

```python
if provider == ServiceProviders.OPENAI.value:
    kwargs["base_url"] = user_config.llm.base_url
    kwargs["reasoning_effort"] = getattr(user_config.llm, "reasoning_effort", None)
    kwargs["verbosity"] = getattr(user_config.llm, "verbosity", None)
```

`create_llm_service_from_provider` (~line 849) — add params and rewrite the branch:

```python
def create_llm_service_from_provider(
    provider, model, api_key, *, correlation_id=None, base_url=None, endpoint=None,
    ..., reasoning_effort: str | None = None, verbosity: str | None = None,
):
    ...
    if provider == ServiceProviders.OPENAI.value:
        kwargs = {}
        if base_url:
            _validate_runtime_service_url(base_url, "base_url")
            kwargs["base_url"] = base_url
        if _is_openai_reasoning_model(model):          # was: "gpt-5" in model
            extra = {}
            if reasoning_effort and reasoning_effort != "auto":
                extra["reasoning_effort"] = reasoning_effort
            if verbosity and verbosity != "auto":
                extra["verbosity"] = verbosity
            return OpenAILLMService(
                api_key=api_key,
                settings=OpenAILLMSettings(model=model, extra=extra),
                **kwargs,
            )
        return OpenAILLMService(
            api_key=api_key,
            settings=OpenAILLMSettings(model=model, temperature=0.1),
            **kwargs,
        )
```

Helper:

```python
def _is_openai_reasoning_model(model: str) -> bool:
    """OpenAI reasoning models accept reasoning_effort/verbosity (gpt-5.x today)."""
    return bool(model) and "gpt-5" in model
```

Behaviour:
- gpt-5.4-mini + default config → `extra={"reasoning_effort":"low","verbosity":"low"}` → **valid**, bug fixed.
- Either value = `auto` → that key is omitted; if both are `auto`, `extra={}` (model defaults).
- Non-reasoning OpenAI model (gpt-4.1) → reasoning params never sent (uses `temperature=0.1` path as before).

### 4.4 Backend — other direct callers of the factory

Two paths call `create_llm_service_from_provider` **directly**, bypassing
`create_llm_service`, so they will not receive the configured `reasoning_effort` /
`verbosity`:

- `services/pipecat/run_pipeline.py:970` — voicemail sub-pipeline when
  `use_workflow_llm=False` (uses a separate `voicemail_config` model, default `gpt-4.1`).
- `services/workflow/qa/node_summary.py:85` — QA / node-summary LLM
  (kwargs from `services/workflow/qa/llm_config.py`).

Decision for this round: **leave these callers unchanged.** Because the new params
default to `None` there, the reasoning branch produces `extra={}` → nothing sent → the
model uses its default. This is safe and, importantly, **removes a latent instance of
the same bug**: today these paths also hit the hard-coded `"minimal"` and would 400 on
a gpt-5.4 model. After the fix they no longer can.

Consequence (accepted): these two paths use the model's default reasoning rather than
the user's configured value. If per-path configurability is wanted later, thread the
values through `qa/llm_config.py` and the voicemail branch. A regression test guards
the "no 400" property (see §6).

### 4.5 Frontend — regenerate client only (`ui/`)

The form is fully schema-driven (`ui/src/components/ServiceConfigurationForm.tsx`):
`enum` fields render as a `Select` (renderFieldInput ~786-816) and are auto-collected
into the save payload (`buildServiceConfig`). So:

1. `cd ui && npm run generate-client` — regenerates `src/client/types.gen.ts`;
   `OpenAillmService` gains `reasoning_effort?: string` and `verbosity?: string`.
2. No edits to `ServiceConfigurationForm.tsx`, `AIModelConfigurationV2Editor.tsx`, or
   `ModelConfigurationV2.tsx`. The two dropdowns appear under the LLM tab when
   provider = OpenAI.
3. Add display labels via the form's `getDisplayName` map (committed, per §3):
   `auto` → "Auto (model default)", `none` → "None (no reasoning)". This is required,
   not optional — `auto` (omit the param) and `none` (explicitly request no reasoning)
   are different behaviours and must be visually distinguishable.

## 5. Backward compatibility / migration

- New fields are optional with defaults; **no DB migration**. Existing configs
  deserialize with `reasoning_effort="low"`, `verbosity="low"`. Verified: the stored
  config is re-parsed through Pydantic on every load
  (`OrganizationAIModelConfigurationV2.model_validate(row.value)` at
  `ai_model_configuration.py:148` and `:277`), so the field defaults apply to existing
  rows without a re-save.
- Behavioural change: old `gpt-5` / `gpt-5-mini` configs previously sent `"minimal"`;
  they now send `"low"`. Both are valid; latency impact is minor. Users wanting the
  old behaviour can pick `minimal` explicitly.

## 6. Verification

1. **Rebuild + redeploy** the self-built API image (see top-level `AGENTS.md`):
   `cd dograh-shuwa && docker build -f api/Dockerfile -t shuwa/dograh-api:latest .`
   then `cd ../deploy/shuwa && docker compose up -d`. Regenerate the UI client and
   rebuild `shuwa/dograh-ui:latest` for the dropdowns.
2. **Bug gone**: run the steps in `00-how-to-reproduce-bug.md` against workflow 1
   (`gpt-5.4-mini`). Expect a non-empty assistant turn and **no** 400 in
   `docker logs shuwa-api-1` (grep `reasoning_effort|unsupported_value` → empty).
3. **Configurable**: in the UI LLM dialog, set `reasoning_effort` and `verbosity`;
   save; confirm they persist via
   `GET /api/v1/organizations/model-configurations/v2` and that the chosen values
   appear in the outgoing request (or that `auto` omits them).
4. **Unit test** for `create_llm_service_from_provider`:
   - `model="gpt-5.4-mini"`, defaults → `extra == {"reasoning_effort":"low","verbosity":"low"}`.
   - `reasoning_effort="auto"`, `verbosity="auto"` → `extra == {}`.
   - `model="gpt-4.1"` → non-reasoning path, no `extra`.
   - **direct-caller safety**: `create_llm_service_from_provider("openai", "gpt-5.4-mini", key)`
     with no `reasoning_effort`/`verbosity` (as the voicemail / QA paths call it) →
     `extra == {}`, i.e. no `"minimal"` and no 400.
5. **Wrapper test** for `create_llm_service`: given a config object with
   `reasoning_effort`/`verbosity` set, assert those values reach
   `create_llm_service_from_provider` (extraction + forwarding works).
6. **Regression** on the reproduced path: extend `tests/test_workflow_text_chat.py`
   so a gpt-5.4 text-chat turn completes without a completion 400.

## 7. Risks and future refinements

- The two dropdowns show for **all** OpenAI models in the UI, including non-reasoning
  ones (gpt-4.1), where the backend ignores them. Harmless, but could be hidden
  per-model later via the existing `model_options` mechanism.
- `_is_openai_reasoning_model` keeps the `"gpt-5"` substring heuristic; if OpenAI ships
  a differently-named reasoning model, update this helper.
- **Future providers**: OpenRouter (proxying OpenAI models) and Azure OpenAI
  (`AzureLLMService`, gpt-5 deployments) can also serve reasoning models but are
  separate provider configs; extending the control to them is out of scope for this
  round.
- **`verbosity` stays sent by default** (`"low"`) for reasoning models. It was already
  accepted (only `reasoning_effort` 400'd), so this is safe today; the same latent risk
  applies if a future model rejects it, mitigated by the `auto` option. Noted for
  awareness — no change required.
- **Independent rollout**: the API change fixes the bug on its own; the UI client regen
  is only needed for the dropdowns to appear. They can ship in either order, so the fix
  is not blocked on the UI rebuild.
- Deploying the fix requires rebuilding the self-built `shuwa/*` images; the running
  `dograh-hq` (official) images are unaffected.

## 8. Implementation finding — tools + `reasoning_effort` (default revised)

While testing the implemented fix, a **second, distinct** OpenAI constraint surfaced
that the original analysis did not anticipate. Fixing the `minimal` error (now sending
`low`) produced a *different* 400:

```
Function tools with reasoning_effort are not supported for gpt-5.4-mini in
/v1/chat/completions. To use function tools, use /v1/responses or set
reasoning_effort to 'none'.
```

Voice agents always send function tools, so this affects the real use case. Direct
probes against `gpt-5.4-mini` **with a function tool** (`chat/completions`):

| `reasoning_effort` | `verbosity` | result |
|---|---|---|
| omitted | omitted | **200** |
| `none` | — | **200** |
| `low` / `medium` / `minimal` | — | **400** (tools + reasoning_effort unsupported) |
| — | `low` | **200** |
| `none` | `low` | **200** |

Conclusions:
- **Any non-`none` `reasoning_effort` 400s when tools are present.** So the agreed
  `low` default is broken for essentially every voice agent on gpt-5.4-mini.
- **`verbosity` is unaffected** by the tools constraint — `low` is fine.

Resolution: **`reasoning_effort` default changed from `low` to `auto`** (omit). `auto`
works with tools and is universally safe across gpt-5.x; `verbosity` default stays
`low`. Users wanting lowest latency on gpt-5.4-mini can explicitly select `none`
(also tools-compatible). Verified end-to-end: with defaults, the reproduction from
`00-how-to-reproduce-bug.md` now returns a real assistant turn and no completion 400.

Note for a future round: driving the LLM through OpenAI's `/v1/responses` API (instead
of `/v1/chat/completions`) would lift the tools-vs-reasoning restriction entirely and
allow real reasoning effort with tools — a larger pipecat-level change, out of scope
here.
