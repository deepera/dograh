"""Drive one scripted text-chat conversation against a Dograh workflow and save every response body.

usage: DOGRAH_API_KEY=… python3 drive_text_chat.py <base-url> <workflow_id> <out-dir> <label> "msg" ...
Saves 00-create.json, NN-message.json, NN-session.json (after each turn completes) and final.json
(the /end response, which carries the whole accumulated session).
"""
import json, os, sys, time, urllib.request, urllib.error

base, wf, out, label, *messages = sys.argv[1:]
key = os.environ["DOGRAH_API_KEY"]
os.makedirs(out, exist_ok=True)


def call(method, path, body=None):
    req = urllib.request.Request(base + path, method=method, headers={"X-API-Key": key, "Content-Type": "application/json", "Accept": "application/json"},
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read().decode() or "null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "null")


def save(name, obj):
    with open(os.path.join(out, name), "w") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def turns(s):
    return (s.get("session_data") or {}).get("turns") or []


def wait(run_id, timeout=180):
    deadline = time.time() + timeout
    while True:
        st, s = call("GET", f"/workflow/{wf}/text-chat/sessions/{run_id}")
        if st != 200:
            raise SystemExit(f"GET session -> {st}: {s}")
        if not any(t.get("status") == "pending" for t in turns(s)):
            return s
        if time.time() > deadline:
            raise SystemExit("turn did not complete in time")
        time.sleep(1)


st, created = call("POST", f"/workflow/{wf}/text-chat/sessions", {"name": label})
save("00-create.json", created)
if st not in (200, 201):
    raise SystemExit(f"create -> {st}: {created}")
run_id = created["workflow_run_id"]
s = wait(run_id)
save("00-session.json", s)
for i, text in enumerate(messages, 1):
    st, r = call("POST", f"/workflow/{wf}/text-chat/sessions/{run_id}/messages", {"text": text})
    save(f"{i:02d}-message.json", r)
    if st not in (200, 201):
        raise SystemExit(f"message {i} -> {st}: {r}")
    s = wait(run_id)
    save(f"{i:02d}-session.json", s)
    if s.get("is_completed"):
        break
st, ended = call("POST", f"/workflow/{wf}/text-chat/sessions/{run_id}/end", {})
save("final.json", ended if st in (200, 201) else s)
last = turns(ended if st in (200, 201) else s)
print(f"workflow {wf}: run {run_id}, {len(last)} turn(s), end -> {st}, state {(ended or {}).get('state')}, completed {(ended or {}).get('is_completed')}")
for t in last:
    a = (t.get("assistant_message") or {}).get("text") or ""
    print(f"  U: {(t.get('user_message') or {}).get('text')}")
    print(f"  A: {a[:100]}")
