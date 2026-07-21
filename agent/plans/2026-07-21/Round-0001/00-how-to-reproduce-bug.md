# How to reproduce — `reasoning_effort: 'minimal'` completion error (Round 0001)

## The bug

When a voice agent is configured to use the `gpt-5.4-mini` model, running a call
test stops with:

```
Pipeline Error
Error during completion: Error code: 400 - {'error': {'message': "Unsupported value:
'reasoning_effort' does not support 'minimal' with this model. Supported values are:
'none', 'low', 'medium', 'high', and 'xhigh'.", 'type': 'invalid_request_error',
'param': 'reasoning_effort', 'code': 'unsupported_value'}}
```

The API sends `reasoning_effort: "minimal"` on the OpenAI chat-completions request,
which `gpt-5.4-mini` rejects.

This can be reproduced **via the API only** (no WebRTC/voice call) through the
text-chat path, which runs the same LLM completion. The HTTP responses stay `200` —
the failure is swallowed into an empty assistant turn — so the proof is in the API
logs.

## Prerequisites

- The `shuwa` deployment (or `dograh-hq`) is running and reachable at
  `http://localhost:8000` (`GET /api/v1/health` → `200`).
- A voice agent (workflow) exists whose LLM is set to `gpt-5.4-mini`.
  In the current data this is workflow **id `1`** ("大嶌屋橘子订购热线 - inbound").
  The model config is BYOK → `openai` / `gpt-5.4-mini` (verify with
  `GET /api/v1/organizations/model-configurations/v2`).
- Credentials come from `deploy/shuwa/.env`:
  `DOGRAH_USER=test@zhhhr.com`, `DOGRAH_PASSWORD=TestAICall`.

## Concrete process

All requests hit base URL `http://localhost:8000/api/v1`.

### 1. Log in and capture the bearer token

```bash
B=http://localhost:8000/api/v1
TOKEN=$(curl -s -X POST "$B/auth/login" \
  -H 'Content-Type: application/json' \
  -d '{"email":"test@zhhhr.com","password":"TestAICall"}' \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['token'])")
```

### 2. Create a text-chat session on the agent

This runs the first (scripted greeting) turn — no LLM yet — and returns a `run_id`.

```bash
RUN_ID=$(curl -s -X POST "$B/workflow/1/text-chat/sessions" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{}' \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['workflow_run_id'])")
echo "run_id=$RUN_ID"
```

### 3. Append a user message — this forces an LLM completion

The agent node now calls `gpt-5.4-mini` with `reasoning_effort: "minimal"`.

```bash
REV=$(curl -s "$B/workflow/1/text-chat/sessions/$RUN_ID" \
  -H "Authorization: Bearer $TOKEN" \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['revision'])")

curl -s -X POST "$B/workflow/1/text-chat/sessions/$RUN_ID/messages" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"text\":\"みかんを1箱注文したいです\",\"expected_revision\":$REV}" \
  | python3 -m json.tool
```

Observed: HTTP `200`, but the newest turn has `user_message` set and
`assistant_message: null` (the completion failed silently).

### 4. Confirm the error in the API logs

```bash
docker logs shuwa-api-1 --since 5m 2>&1 \
  | grep -iE "reasoning_effort|Error during completion|unsupported_value" | tail -5
```

Expected (for the matching `run_id`):

```
run_id=<N> | HTTP Request: POST https://api.openai.com/v1/chat/completions "HTTP/1.1 400 Bad Request"
run_id=<N> | ERROR | OpenAILLMService#... exception: Error during completion: Error code: 400 -
  {'error': {'message': "Unsupported value: 'reasoning_effort' does not support 'minimal' with this
   model. Supported values are: 'none', 'low', 'medium', 'high', and 'xhigh'.",
   'type': 'invalid_request_error', 'param': 'reasoning_effort', 'code': 'unsupported_value'}}
run_id=<N> | WARNING | Pipeline error for workflow run <N>: ErrorFrame#...(... fatal: False)
```

This matches the UI voice-test error exactly.

## Notes

- Each reproduction creates a `textchat` workflow run in the DB (harmless test data).
- If the container is `dograh-hq` instead of `shuwa`, use `docker logs dograh-hq-api-1`.
- Not investigated/fixed here (out of scope for this step). The value is emitted from
  `api/services/pipecat/service_factory.py` (`extra={"reasoning_effort": "minimal", ...}`)
  — left for the analysis step.
