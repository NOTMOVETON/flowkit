"""Build complete instance scaffolds before publishing them."""

import ctypes
import errno
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import uuid

import yaml

from . import packages
from .storage_error import FlowError
from .yamlio import Dumper, Loader, dump, load


PLACEHOLDER = re.compile(r"\{\{(instance_id|extension|project)\}\}")
AT_FDCWD = -100
RENAME_NOREPLACE = 1


def render(text, name, values):
    if not PLACEHOLDER.search(text):
        return text
    if Path(name).suffix.lower() not in {".yaml", ".yml"}:
        return PLACEHOLDER.sub(lambda match: values[match[1]], text)
    # Compose with plain text tokens so unquoted placeholders parse as strings.
    # Change scalar node values before serialization to keep inserted text quoted
    # where necessary, including within a longer templated path.
    token = f"flowkit_placeholder_{uuid.uuid4().hex}_"
    tokens = {token + key: value for key, value in values.items()}
    pattern = re.compile(token + r"(?:instance_id|extension|project)")
    parsed = PLACEHOLDER.sub(lambda match: token + match[1], text)
    try:
        documents = list(yaml.compose_all(parsed, Loader=Loader))
    except yaml.YAMLError as exc:
        raise FlowError(f"Invalid instance template YAML in {name}: {exc}") from exc
    nodes = documents.copy()
    visited = set()
    while nodes:
        node = nodes.pop()
        if node in visited:
            continue
        visited.add(node)
        if isinstance(node, yaml.ScalarNode):
            node.value = pattern.sub(lambda match: tokens[match[0]], node.value)
        elif isinstance(node, yaml.SequenceNode):
            nodes.extend(node.value)
        else:
            for key, value in node.value:
                nodes.extend((key, value))
    return yaml.serialize_all(documents, Dumper=Dumper, allow_unicode=True)


def publish(stage, target):
    """Use Linux's atomic exclusive rename, which also preserves empty targets."""
    rename = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
    if rename is None:
        raise FlowError("This platform does not support atomic instance directory creation")
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(AT_FDCWD, os.fsencode(stage), AT_FDCWD, os.fsencode(target), RENAME_NOREPLACE) != 0:
        error = ctypes.get_errno()
        if error == errno.EEXIST:
            raise FlowError(f"Instance directory already exists: {target}")
        raise OSError(error, os.strerror(error), str(target))


def remove_uncommitted(target, identity, files, directories):
    try:
        current = target.lstat()
    except FileNotFoundError:
        return
    if (current.st_dev, current.st_ino) != identity:
        return
    # Preserve a directory if another process has already edited its contents.
    paths = {path.relative_to(target).as_posix(): path for path in target.rglob("*")}
    if paths.keys() != files.keys() | directories:
        return
    if any(paths[name].is_symlink() or not paths[name].is_dir() for name in directories):
        return
    if any(paths[name].is_symlink() or not paths[name].is_file()
           or paths[name].read_bytes() != text.encode("utf-8") for name, text in files.items()):
        return
    shutil.rmtree(target)


def create_parents(path, rollback):
    missing = []
    while not path.exists():
        missing.append(path)
        path = path.parent
    for path in reversed(missing):
        try:
            path.mkdir()
        except FileExistsError:
            if not path.is_dir():
                raise
        else:
            rollback.callback(remove_empty_directory, path, path.stat())


def remove_empty_directory(path, original):
    try:
        if os.path.samestat(path.lstat(), original):
            path.rmdir()
    except OSError:
        pass


def create(engine, args, rollback):
    identifier = packages.safe_id(args["id"])
    if engine.store.find("instance", identifier):
        raise FlowError(f"Instance is already registered: {identifier}")
    package = engine.store.get("package", args["extension"])
    requested = Path(args["path"])
    target = requested.parent.resolve() / requested.name
    if target.exists() or target.is_symlink():
        raise FlowError(f"Instance directory already exists: {target}")
    project = Path(args["project"]).resolve() if "project" in args else target
    values = {"instance_id": identifier, "extension": package["id"], "project": str(project)}
    files = {}
    prefix = package["manifest"].get("instance_template")
    if prefix:
        for name, content in package["files"].items():
            if name.startswith(prefix + "/"):
                relative = name[len(prefix) + 1:]
                files[relative] = render(content, relative, values)
    config = load(files["instance.yaml"]) if "instance.yaml" in files else {"format_version": 1}
    if not isinstance(config, dict):
        raise FlowError("Instance template instance.yaml must be a YAML mapping")
    for key, value in (("id", identifier), ("extension", package["id"])):
        if key in config and config[key] != value:
            raise FlowError(f"Instance template {key} must match the requested value")
        config[key] = value
    files["instance.yaml"] = dump(config)
    create_parents(target.parent, rollback)
    with TemporaryDirectory(dir=target.parent, prefix=".flowkit-instance-") as temporary:
        stage = Path(temporary) / target.name
        stage.mkdir()
        directories = set()
        for name, content in files.items():
            path = stage / name
            path.parent.mkdir(exist_ok=True, parents=True)
            directories.update(parent.relative_to(stage).as_posix() for parent in path.parents
                               if parent != stage and parent.is_relative_to(stage))
            path.write_text(content, encoding="utf-8")
        record = engine._register_instance(stage / "instance.yaml")
        record["config_path"] = str(target / "instance.yaml")
        engine.store.put("instance", identifier, record)
        stat = stage.stat()
        publish(stage, target)
        rollback.callback(remove_uncommitted, target, (stat.st_dev, stat.st_ino), files, directories)
    return record
