"""An extension whose operation uses secrets in the way its input says."""

from __future__ import annotations

HANDLER = '''\
import base64, json, os, pathlib, sys, time
request = json.load(sys.stdin)
do = request["inputs"].get("do", "look")
value = os.environ.get("FLOWKIT_SECRET_API_KEY", "")
file = os.environ.get("FLOWKIT_SECRET_LOGIN_FILE")
result, state, files = {}, {}, []
if do == "look":
    result = {"has": bool(value), "names": sorted(os.environ), "request": json.dumps(request),
              "check": base64.b64encode(value.encode()).decode(), "file": file}
elif do == "echo":
    result = {"out": f"key={value};", "deep": [{value: value}]}
    state = {"log": {"last": value}}
elif do == "escaped":
    result = {"out": json.dumps(value) + repr(value)}
elif do == "file":
    result = {"out": pathlib.Path(file).read_text()}
elif do == "stderr":
    sys.stderr.write("cannot use " + value + "\\n")
    raise SystemExit(3)
elif do == "traceback":
    raise ValueError(value)
elif do == "long":
    sys.stderr.write("a" * 9000 + value + "b" * 4090)
    raise SystemExit(3)
elif do == "hang":
    sys.stderr.write("trying " + value[:-3])
    sys.stderr.flush()
    time.sleep(60)
elif do == "unknown-part":
    state = {value: {}}
elif do == "invalid":
    result = {"has": value}
elif do == "keep":
    state = request["state"]
print(json.dumps({"result": result, "state": state, "files": files}))
'''
FILES = {
    "contracts/use.yaml": "properties: {do: What to do, path: Path, id: Id, event: Event, edition: {type: integer}}\n",
    "contracts/used.yaml": ("properties: {has: {type: boolean}, names: {type: array}, request: Request, "
                            "check: {type: string}, file: {}, out: Out, deep: {type: array}}\n"),
    "contracts/log.yaml": "properties: {last: {type: string}}\n",
    "scripts/use.py": HANDLER,
}
_OPERATION = {"inputs": "contracts/use.yaml", "outputs": "contracts/used.yaml", "handler": "scripts/use.py"}
NEEDS = {"api-key": {"description": "Key of the service"},
         "login": {"description": "Login file", "as": "file", "required": False}}
OPERATIONS = {
    "use": {**_OPERATION, "description": "Use the key", "secrets": ["api-key", "login"]},
    "plain": {**_OPERATION, "description": "Use nothing"},
}
MANIFEST = {
    "operations": OPERATIONS, "secrets": NEEDS,
    "skills": {"do": {"description": "Do", "instructions": "method", "operations": ["use"]}},
    "types": {"tracked": {"description": "Handled by code", "on_change": {"operation": "use"}}},
    "relations": None,
    "state": {"works": "core.works", "log": {"kind": "document", "schema": "contracts/log.yaml"}},
}
VALUE = "fake-Zq7\"é\\x-0123456789"
