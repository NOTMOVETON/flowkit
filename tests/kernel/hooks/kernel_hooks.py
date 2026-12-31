"""An extension with change rules, for the hook tests."""

from __future__ import annotations

HANDLER = '''\
import json, pathlib, sys
request = json.load(sys.stdin)
inputs, folder = request["inputs"], pathlib.Path(request["system"]["folder"])
log = request["state"]["log"]
source = folder / inputs["path"]
text = source.read_text()
if "fail" in text:
    sys.exit(3)
if "edit" in text:
    source.write_text("rewritten by the hook\\n")
    (folder / "reports").mkdir(exist_ok=True)
    (folder / "reports/made.md").write_text("made by the hook\\n")
    other = folder / "plain/other.md"
    if other.exists():
        other.write_text("other, by the hook\\n")
count = log.get("count", 0) + 1
print(json.dumps({"result": {"seen": inputs, "run": count}, "state": {"log": {"count": count}}}))
'''
FILES = {
    "contracts/change.yaml": ("required: [path, id, event, edition]\nproperties: {path: Path, id: Id, event: Event, "
                              "edition: {type: integer}}\n"),
    "contracts/seen.yaml": "properties: {seen: {type: object}, run: {type: integer}}\n",
    "contracts/log.yaml": "properties: {count: {type: integer}}\n",
    "scripts/hook.py": HANDLER,
}
MANIFEST = {
    "operations": {"react": {"description": "React", "inputs": "contracts/change.yaml",
                             "outputs": "contracts/seen.yaml", "handler": "scripts/hook.py"}},
    "skills": {"do": {"description": "Do", "instructions": "method"}},
    "types": {"report": {"description": "A report", "on_change": {"hint": "Type hint"}},
              "tracked": {"description": "Handled by code", "on_change": {"operation": "react"}}},
    "state": {"works": "core.works", "log": {"kind": "document", "schema": "contracts/log.yaml"}},
}
