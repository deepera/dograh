# NowNextAI / FunCloud — Anthropic-compatible gateway: initial test

**Tested:** 2026-08-07 · **Round:** 0002 · **Outcome:** works, with three deviations from
the official Anthropic API that any integration must account for.

This records a credential test run before implementing Anthropic support. Round 0002 targets
the **official** Anthropic API; this gateway is a separate option and is documented here so
the findings are not lost. Nothing in the codebase depends on it yet.

Credentials are not in this file. They live wherever deployment secrets live; the token
shape is described below so a future one can be recognised.

## Summary

| | |
|---|---|
| Provider | An Anthropic-API-compatible gateway fronting **AWS Bedrock** (responses carry `msg_bdrk_…` ids and an `amazon-bedrock-invocationMetrics` block) |
| Hosts | `https://api.funcloud.ai` and `https://nownextai.com/v1/official` — same backend, same entitlements, equivalent latency |
| Credential | **Not** an Anthropic key. A gateway-issued token; `api.anthropic.com` rejects it with `401 invalid x-api-key` |
| Models | `global.anthropic.` prefix required. Confirmed working: `claude-opus-4-7`, `claude-opus-4-8`, `claude-sonnet-5` |
| Voice-path capabilities | All pass: SSE streaming, tool calling with `tool_result` round-trip, top-level `system`, leading assistant message, full `usage`, prompt caching |
| Latency | TTFT median **1.9–2.5s**, with occasional 3–4s outliers — the main obstacle to using it for voice |

## The credential

Two tokens were tested. Both are `<base64url-JSON>.<base64-HMAC>` — superficially JWT-like
but with no header segment — and both decode to the same account:

```json
{"user_id": 815, "expires": 1941625668, "issued_at": 1786105668, "extra": null}
```

Anthropic's own keys are opaque `sk-ant-api03-…` strings carrying no claims, which is the
quickest way to tell the two apart. `expires` is a promise by the issuer, not by Anthropic;
the tokens tested were valid into 2031.

## Endpoints

| Host | `base_url` for the Anthropic SDK | Note |
|---|---|---|
| `api.funcloud.ai` | `https://api.funcloud.ai` | preferred — sits at the root, so the SDK's own `/v1/messages` suffix composes normally |
| `nownextai.com` | `https://nownextai.com/v1/official` | works; needs the extra path prefix |

`POST {base_url}/v1/messages` is implemented. **`GET /v1/models` is not** — see gotcha 2.

## Authentication

Both header styles are accepted:

```
x-api-key: <token>                 # what the Anthropic SDK sends by default
Authorization: Bearer <token>      # also works
```

So pipecat's stock `AsyncAnthropic` client needs no auth customisation — only `api_key` and
`base_url`. A corrupted or absent token returns `401` with
`{"type":"error","error":{"type":"authentication_error","message":"API KEY 权限验证失败…"}}`.

## Model ids

Ids must be namespaced `global.anthropic.<model>`. Tested against account 815:

| id | result |
|---|---|
| `global.anthropic.claude-opus-4-7` | **200** |
| `global.anthropic.claude-opus-4-8` | **200** |
| `global.anthropic.claude-sonnet-5` | **200** |
| `global.anthropic.claude-opus-4-6` | 500 — not available, though the vendor listed it as supported |
| `global.anthropic.claude-haiku-4-5` | 500 — no Haiku tier |
| `global.anthropic.claude-sonnet-4-6` | 500 |
| any id without the `global.anthropic.` prefix | 500 — see gotcha 1 |

The absence of Haiku matters for voice: the cheapest, fastest tier is not on offer here.

## Capabilities for the voice path

Verified on all three working models:

| Capability | Result |
|---|---|
| Non-streaming `POST /v1/messages` | works |
| SSE streaming | works — standard `message_start` / `content_block_delta` / `message_stop` events |
| Tool calling | works — the model emitted `tool_use`, and a following `tool_result` turn was accepted and answered. This is what workflow node transitions are built on. |
| Leading assistant message | **accepted** (200). A greeting-first outbound flow is not rejected. |
| Top-level `system` | works, both as a string and as a content-block array |
| `usage` accounting | complete: `input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `output_tokens_details.thinking_tokens`, `service_tier` |
| Prompt caching | works — see below |

## Latency

Time to first token, four streaming runs each, short prompt:

| Model | Host | TTFT samples | Median |
|---|---|---|---|
| `claude-opus-4-8` | funcloud | 1.87, 1.74, 1.64, 3.09 | **1.87s** |
| `claude-opus-4-8` | nownextai | 3.91, 2.01, 1.79, 2.01 | **2.01s** |
| `claude-sonnet-5` | funcloud | 2.25, 2.38, 2.46, 3.43 | **2.46s** |
| `claude-sonnet-5` | nownextai | 2.13, 2.54, 2.57, 2.30 | **2.54s** |

With a ~1,800-token system prompt: `claude-opus-4-8` 1.67s, `claude-sonnet-5` 4.30s.

Three observations:

- **The two hosts are equivalent.** The apparent gap in single samples is inside the run-to-run spread.
- **Sonnet-5 is not faster than Opus-4-8 here**, and is noticeably noisier — the reverse of the usual tier assumption. Any model ladder for this gateway must be built from measurements, not from expectations.
- **Roughly a second is gateway overhead.** Bedrock's own `amazon-bedrock-invocationMetrics` reported `firstByteLatency` ≈ 1032ms on a call whose end-to-end TTFB was ≈ 2.1s.

For a voice agent this is the blocking issue: ~2s before the first token, plus occasional
3–4s outliers, sits well above what a caller tolerates. The outliers matter more than the
median — a one-in-four chance of a multi-second pause is heard as a dropped call.

## Prompt caching

`cache_control: {"type": "ephemeral"}` on the system block behaves correctly:

```
run 1: cache_write=1817  cache_read=0     TTFT 2.44s
run 2: cache_write=0     cache_read=1817  TTFT 3.40s
```

The cache is honoured, so the cost saving is available. **No latency benefit was observed**
in this test — TTFT is dominated by the gateway hop, not by prompt processing.

## Gotchas

1. **The quota error is not a quota error.** An unrecognised model id returns
   `HTTP 500` with
   `{"type":"error","error":{"type":"api_error","message":"该模型[X]没有Quota，请检查模型名称或者联系管理员配资源"}}`
   — *"this model has no quota, check the model name or ask an administrator to allocate
   resources"*. An id that is simply misspelled, and an id that is genuinely unprovisioned,
   are indistinguishable: an invented id produces the identical message. During this test
   that reading cost a wrong diagnosis (an escalation to the vendor was nearly raised for
   what was only a missing `global.anthropic.` prefix). **Before concluding "no quota",
   confirm the prefix.**

2. **`GET /v1/models` returns HTTP 200 with an error body.** Both hosts answer
   `{"code":-1,"code_msg":"path no route"}` with status **200**. A key validator that
   checks `status_code == 200` would declare an unusable configuration valid. Validate by
   parsing the body as a model list, not by status alone.

3. **Failures arrive as HTTP 500 in an Anthropic-shaped envelope.** Quota and unknown-model
   errors are `500`, not the `400`/`404`/`429` the official API would use, while the JSON
   body mimics Anthropic's `{"type":"error","error":{…}}` shape. Error classification keyed
   on status code will mis-bucket these as server faults.

## Implications for a Dograh integration

If this gateway is ever wired up, on top of the plain Anthropic provider it needs:

- `base_url` = `https://api.funcloud.ai` (the `base_url` field the Anthropic provider already plans to expose covers this — no extra code).
- Model ids entered with the `global.anthropic.` prefix. `allow_custom_input` on the model field covers this without a code change, but the prefix must be documented or every id will look "unquotaed".
- A key validator that does not depend on `GET /v1/models` (gotcha 2), which is the same conclusion the requirements reached for non-default `base_url` values generally.
- A latency budget review before any production voice use (see above).

## Reproducing

```bash
TOKEN=<token>
curl -sS -N https://api.funcloud.ai/v1/messages \
  -H "x-api-key: $TOKEN" \
  -H "anthropic-version: 2023-06-01" \
  -H "content-type: application/json" \
  -d '{"model":"global.anthropic.claude-opus-4-8","max_tokens":32,"stream":true,
       "messages":[{"role":"user","content":"hi"}]}'
```

A fuller probe — model matrix, streaming TTFT, `tool_use` → `tool_result` round-trip,
leading-assistant-message check — was written for this test but lives outside the repo; the
curl above plus the tables in this document are enough to re-verify the findings.

---

*This file is intentionally outside the Mintlify navigation in `docs/docs.json`: it is a
fork-local reference note, not a published documentation page.*
