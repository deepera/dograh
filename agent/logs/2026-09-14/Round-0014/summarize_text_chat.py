# reads one saved response body (the last one of a conversation is enough: the
# session accumulates) and prints the comparable shape
import json, sys
d = json.load(open(sys.argv[1]))
turns = (d.get("session_data") or {}).get("turns") or []
events = [e for t in turns for e in (t.get("events") or [])]
out = {
    "state": d.get("state"),
    "is_completed": d.get("is_completed"),
    "current_node_id": (d.get("checkpoint") or {}).get("current_node_id"),
    "nodes": [e["payload"]["node_id"] for e in events if e["type"] == "node_transition"],
    "tools": [e["payload"]["function_name"] for e in events if e["type"] == "tool_call_started"],
    "vars": sorted(((d.get("checkpoint") or {}).get("gathered_context") or {}).keys()),
    "run_vars": sorted((d.get("gathered_context") or {}).keys()),
    "faults": [e["type"] for e in events
               if e["type"] in ("execution_error", "session_cancelled")],
    "ends": [e["payload"].get("reason") for e in events if e["type"] == "session_end"],
}
print(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True))
