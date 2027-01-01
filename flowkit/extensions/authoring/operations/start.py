"""Publish the template as the complete contents of a new extension folder."""

import json
import os
from pathlib import Path
import shutil
import stat
import sys
from tempfile import mkdtemp

MANIFEST = "extension.yaml"
PRIVATE_FOLDERS = {".git", ".flowkit", ".secrets"}
DIRECTORY = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW


def _enter_parent(root: Path, parts: tuple[str, ...]) -> tuple[str, ...]:
    """Anchor relative writes to the closest existing parent of the destination."""
    current = os.open(root, DIRECTORY)
    try:
        index = 0
        for name in parts[:-1]:
            try:
                child = os.open(name, DIRECTORY, dir_fd=current)
            except FileNotFoundError:
                break
            os.close(current)
            current = child
            index += 1
        # The handler is a separate process that answers one request.
        os.fchdir(current)
        return parts[index:]
    finally:
        os.close(current)


def _filled(text: str, values: dict[str, str]) -> str:
    """Replace the top-level fields of the manifest. A JSON string is valid YAML too."""
    lines = []
    for line in text.splitlines(keepends=True):
        key = line.partition(":")[0]
        lines.append(f"{key}: {json.dumps(values[key], ensure_ascii=False)}\n" if key in values else line)
    return "".join(lines)


def _publish(template: Path, files: list[str], parts: tuple[str, ...], values: dict[str, str]) -> None:
    """Build the tree privately and move it into place in one operation."""
    destination = parts[0]
    mode = 0o700
    try:
        existing = os.open(destination, DIRECTORY)
    except FileNotFoundError:
        pass
    else:
        try:
            if len(parts) > 1 or os.listdir(existing):
                raise FileExistsError
            mode = stat.S_IMODE(os.fstat(existing).st_mode)
        finally:
            os.close(existing)

    stage = Path(os.path.basename(mkdtemp(prefix=".flowkit-start-", dir=".")))
    try:
        target = stage
        for part in parts[1:]:
            target /= part
            target.mkdir(mode=0o700)
        for name in files:
            text = (template / name).read_text(encoding="utf-8")
            if name == MANIFEST:
                text = _filled(text, values)
            file = target / name
            file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            file.touch(mode=0o600, exist_ok=False)
            file.write_text(text, encoding="utf-8")
        stage.chmod(mode)
        os.replace(stage, destination)
    except BaseException:
        stage.chmod(0o700)
        shutil.rmtree(stage)
        raise


def main() -> dict[str, object]:
    """Answer one request."""
    request = json.load(sys.stdin)
    inputs, root = request["inputs"], Path(request["system"]["root"])
    folder = inputs.get("folder", f"extensions/{inputs['id']}")
    failure = {"created": False, "folder": folder}
    if inputs["id"] == "core":
        return {**failure, "problem": "Core belongs to FlowKit. Choose another extension id."}
    path = Path(folder)
    if (path.is_absolute() or not path.parts or ".." in path.parts or "\\" in folder
            or any(ord(char) < 32 or ord(char) == 127 for char in folder)):
        return {**failure, "problem": "Choose a folder relative to the project root."}
    if PRIVATE_FOLDERS.intersection(path.parts):
        return {**failure, "problem": "Choose a folder outside the private folders of the project."}
    # The initial working directory of an operation is the folder of its extension.
    template = Path.cwd() / "template"
    try:
        entries = [] if template.is_symlink() else sorted(template.rglob("*"))
        files = [item.relative_to(template).as_posix() for item in entries if item.is_file()]
        if MANIFEST not in files or any(item.is_symlink() for item in entries):
            return {**failure, "problem": "Restore the template with extension.yaml and no symbolic links."}
        parts = _enter_parent(root, path.parts)
        _publish(template, files, parts, {"id": inputs["id"], "description": inputs["description"]})
    except FileExistsError:
        return {**failure, "problem": "Choose a new or empty folder."}
    except (OSError, UnicodeError):
        return {**failure, "problem": "Choose a writable project folder with no symbolic links and check the template."}
    return {"created": True, "folder": path.as_posix(), "files": files}


if __name__ == "__main__":
    json.dump({"result": main()}, sys.stdout)
