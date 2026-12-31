"""An extension whose one operation does what its input says, for the tests of handlers and calls."""

from __future__ import annotations

HANDLER = '''\
import json
import sys
import time

request = json.load(sys.stdin)
done = request["inputs"]["done"]
state = request["state"]
if done == "timeout":
    time.sleep(60)
elif done == "exit":
    print("internal diagnostic", file=sys.stderr)
    sys.exit(2)
elif done == "oversized":
    sys.stdout.write("x" * (2 * 1024 * 1024))
elif done == "noisy":
    sys.stderr.write("x" * (2 * 1024 * 1024))
elif done == "duplicate":
    print('{"result":{"done":"a","done":"b"}}')
elif done == "nonfinite":
    print('{"result":{"done":1e1000}}')
elif done == "malformed":
    print("log line")
    print(json.dumps({"result": {"done": done}}))
elif done == "reserved":
    print(json.dumps({"result": {"done": done, "ok": True}}))
elif done == "invalid-state":
    print(json.dumps({"result": {"done": done}, "state": {"notes": {"n": {"text": "n"}}, "progress": {"other": 1}}}))
elif done == "unknown-part":
    print(json.dumps({"result": {"done": done}, "state": {"none": {}}}))
elif done == "invalid-output":
    print(json.dumps({"result": {"done": 7}, "state": {"progress": {"done": done}}}))
elif done == "read":
    print(json.dumps({"result": {"done": json.dumps([state, request["system"]])}}))
elif done == "works":
    works = state["works"]
    print(json.dumps({"result": {"done": done}, "state": {"works": dict(reversed(works.items()))}}))
else:
    print(json.dumps({"result": {"done": done}, "state": {"progress": {**state.get("progress", {}), "done": done}}}))
'''
FILES = {
    "contracts/done.yaml": "required: [done]\nproperties: {done: {type: string, pattern: '\\S'}}\n",
    "contracts/progress.yaml": "properties: {done: {type: string}}\n",
    "contracts/note.yaml": "required: [text]\nproperties: {text: The text}\n",
    "scripts/progress.py": HANDLER,
}
OPERATION = {"description": "Save progress", "inputs": "contracts/done.yaml", "outputs": "contracts/done.yaml",
             "handler": "scripts/progress.py"}
MANIFEST = {
    "operations": {"progress": OPERATION},
    "skills": {"check": {"description": "Check", "instructions": "instructions/check.md", "operations": ["progress"]}},
    "state": {"works": "core.works", "progress": {"kind": "document", "schema": "contracts/progress.yaml"},
              "notes": {"kind": "records", "fields": "contracts/note.yaml"}},
}


def with_handler(code: str, **operation) -> dict:
    """Return manifest changes and files for an extension with another handler."""
    return {**MANIFEST, "operations": {"progress": {**OPERATION, **operation}},
            "files": {**FILES, "scripts/progress.py": code}}
