"""Copy the template into a new extension folder and put the id and the description in."""

import json
from pathlib import Path
import sys

MANIFEST = "extension.yaml"
# The working directory of an operation is the folder of its extension.
TEMPLATE = Path("template").resolve()


def refusal(target, root):
    """Say why the folder cannot be used; empty when it can."""
    if target == root or not target.is_relative_to(root):
        return "The folder must lie inside the project."
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        return "The folder already has content."
    return ""


def filled(text, values):
    """Replace the top-level fields of the manifest. A JSON string is valid YAML too."""
    lines = []
    for line in text.splitlines(keepends=True):
        key = line.partition(":")[0]
        lines.append(f"{key}: {json.dumps(values[key], ensure_ascii=False)}\n" if key in values else line)
    return "".join(lines)


def main():
    """Answer one request."""
    request = json.load(sys.stdin)
    inputs, root = request["inputs"], Path(request["system"]["root"]).resolve()
    folder = inputs.get("folder", f"extensions/{inputs['id']}")
    target = (root / folder).resolve()
    problem = refusal(target, root)
    if problem:
        return {"created": False, "folder": folder, "problem": problem}
    files = sorted(path.relative_to(TEMPLATE).as_posix() for path in TEMPLATE.rglob("*") if path.is_file())
    for name in files:
        text = (TEMPLATE / name).read_text(encoding="utf-8")
        if name == MANIFEST:
            text = filled(text, {"id": inputs["id"], "description": inputs["description"]})
        file = target / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    return {"created": True, "folder": target.relative_to(root).as_posix(), "files": files}


json.dump({"result": main()}, sys.stdout)
