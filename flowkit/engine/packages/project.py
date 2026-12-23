"""Load project declarations and switch exact package releases."""

from pathlib import Path

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode
from yaml.tokens import ScalarToken

from flowkit.engine.files import load_yaml, project_lock, read_text, write_text
from flowkit.engine.model import EngineError, Instance, Project

from .common import fields, mapping, name, reference, string
from .distribution import load_package

MANIFEST = "flowkit.yaml"


def _instance_config(value: object, address: str) -> dict:
    label = f"instance {address}"
    config = mapping(value, label)
    fields(
        config,
        {"package", "name", "description", "project", "assemblies", "use", "instructions", "delegation", "notes"},
        label,
        required=("package",),
    )
    reference(config["package"], f"{label}.package")
    for key in ("name", "description"):
        if key in config:
            string(config[key], f"{label}.{key}")
    if "project" in config:
        project = mapping(config["project"], f"{label}.project")
        fields(project, {"description", "instructions", "code", "documentation"}, f"{label}.project")
        for key, path in project.items():
            string(path, f"{label}.project.{key}")
    for key in ("assemblies", "instructions", "use"):
        if key in config:
            mapping(config[key], f"{label}.{key}")
    if "delegation" in config:
        delegation = mapping(config["delegation"], f"{label}.delegation")
        fields(delegation, {"context"}, f"{label}.delegation")
        if "context" in delegation:
            mapping(delegation["context"], f"{label}.delegation.context")
    if "notes" in config and type(config["notes"]) is not bool:
        raise EngineError("invalid_project", f"{label}.notes must be a boolean")
    return config


def _project_from_config(root: Path, config: dict) -> Project:
    fields(config, {"format", "entry", "instances", "spaces"}, "project", required=("format",))
    if type(config["format"]) is not int or config["format"] != 1:
        raise EngineError("invalid_project", "Project format must be the integer 1")

    instances = {}
    spaces = {}
    packages = {}

    def collect(scope: dict, prefix: str, space: dict) -> None:
        label = f"space {prefix}" if prefix else "project"
        local_instances = mapping(scope.get("instances", {}), f"{label}.instances")
        local_spaces = mapping(scope.get("spaces", {}), f"{label}.spaces")
        collisions = local_instances.keys() & local_spaces.keys()
        if collisions:
            raise EngineError("invalid_project", f"{label} has conflicting instance and space names", names=sorted(collisions))
        for segment, value in local_instances.items():
            name(segment, f"{label} instance name")
            address = f"{prefix}.{segment}" if prefix else segment
            instance = _instance_config(value, address)
            ref = instance["package"]
            if ref not in packages:
                packages[ref] = load_package(root, ref)
            instances[address] = Instance(address, packages[ref], instance, space)
        for segment, value in local_spaces.items():
            name(segment, f"{label} space name")
            address = f"{prefix}.{segment}" if prefix else segment
            child = mapping(value, f"space {address}")
            fields(child, {"name", "description", "instructions", "instances", "spaces"}, f"space {address}")
            for key in ("name", "description", "instructions"):
                if key in child:
                    string(child[key], f"space {address}.{key}")
            spaces[address] = child
            collect(child, address, child)

    collect(config, "", {})
    if "entry" in config:
        entry = config["entry"]
        if not isinstance(entry, list):
            raise EngineError("invalid_project", "Project entry must be an ordered list of instance addresses")
        seen = set()
        for address in entry:
            if not isinstance(address, str) or address not in instances:
                raise EngineError("invalid_project", "Project entry refers to an unknown instance", address=address)
            if address in seen:
                raise EngineError("invalid_project", "Project entry repeats an instance", address=address)
            seen.add(address)
    return Project(root, config, instances, spaces)


def _validate_project(project: Project) -> None:
    # The context resolver also imports the package loader for resource access.
    from flowkit.engine.context import validate_project

    validate_project(project)


def _validate_saved_state(project: Project, address: str) -> None:
    # Selection and operation dispatch share the project lock. Leave a project
    # that has never persisted any state free of a new, empty service database.
    store = project.root / ".flowkit/engine/store.sqlite3"
    if store.exists() or store.is_symlink():
        from flowkit.engine.services import state_read

        state_read(project, address)


def load_project(root: Path) -> Project:
    """Read and validate the complete project and its exact installed releases."""
    root = Path(root).resolve()
    text = read_text(root, MANIFEST, reject_hardlinks=True)
    project = _project_from_config(root, load_yaml(text, source=MANIFEST))
    _validate_project(project)
    return project


def _child(node: MappingNode, key: str) -> Node:
    return next(value for field, value in node.value if field.value == key)


def _binding_node(document: Node, address: str) -> ScalarNode:
    segments = address.split(".")
    parent = document
    for segment in segments[:-1]:
        parent = _child(_child(parent, "spaces"), segment)
    return _child(_child(_child(parent, "instances"), segments[-1]), "package")


def _reference_count(node: Node, target: Node, counts: dict[int, int]) -> int:
    """Count paths to a node, capped at two, including paths through aliases."""
    if node is target:
        return 1
    identity = id(node)
    if identity in counts:
        return counts[identity]
    if isinstance(node, MappingNode):
        children = [child for pair in node.value for child in pair]
    elif isinstance(node, SequenceNode):
        children = node.value
    else:
        children = []
    count = 0
    for child in children:
        count += _reference_count(child, target, counts)
        if count >= 2:
            break
    counts[identity] = min(count, 2)
    return counts[identity]


def _replace_binding(text: str, address: str, previous: str, ref: str) -> str:
    document = yaml.compose(text, Loader=yaml.SafeLoader)
    binding = _binding_node(document, address)
    if _reference_count(document, binding, {}) != 1:
        raise EngineError("shared_binding", "Changing this YAML alias would change another declaration", address=address)

    # Node marks may include an anchor or an explicit tag. Scanner marks identify
    # only the scalar, so both a tag and an unused anchor remain intact.
    token = next(
        token for token in yaml.scan(text, Loader=yaml.SafeLoader)
        if isinstance(token, ScalarToken)
        and token.start_mark.index >= binding.start_mark.index
        and token.end_mark.index == binding.end_mark.index
    )
    start = token.start_mark.index
    finish = token.end_mark.index
    scalar = text[start:finish]
    value_start = scalar.rfind(previous)
    if value_start != -1:
        # A block scalar may also mention the old value in its header comment.
        # Its actual content comes last and is the exact reference.
        value_end = value_start + len(previous)
        replacement = scalar[:value_start] + ref + scalar[value_end:]
    elif token.style in ("'", '"'):
        # An escaped or line-continued YAML string may have no literal spelling
        # of its value. Preserve the quoting style of that scalar.
        replacement = token.style + ref + token.style
    else:
        raise EngineError("invalid_project", "Cannot locate the selected package scalar", address=address)
    return text[:start] + replacement + text[finish:]


def select_package(root: Path, address: str, ref: str, expected: str) -> dict:
    """Atomically select one release after validating the resulting project."""
    root = Path(root).resolve()
    reference(ref)
    reference(expected, "expected")
    with project_lock(root):
        text = read_text(root, MANIFEST, reject_hardlinks=True)
        project = _project_from_config(root, load_yaml(text, source=MANIFEST))
        if not isinstance(address, str) or address not in project.instances:
            raise EngineError("unknown_instance", "Unknown instance address", address=address)
        previous = project.instances[address].package.ref
        if previous != expected:
            raise EngineError("stale_selection", "The instance package selection changed", address=address, expected=expected, actual=previous)
        if previous.split("@", 1)[0] != ref.split("@", 1)[0]:
            raise EngineError("package_mismatch", "An instance can only select another release of its package", address=address, previous=previous, ref=ref)
        if previous == ref:
            _validate_project(project)
            return {"address": address, "previous": previous, "ref": ref, "status": "unchanged"}

        updated = _replace_binding(text, address, previous, ref)
        candidate = _project_from_config(root, load_yaml(updated, source=MANIFEST))
        if candidate.instances[address].package.ref != ref:
            raise EngineError("invalid_project", "Replacement did not select the requested release", address=address)
        _validate_project(candidate)
        _validate_saved_state(candidate, address)
        if read_text(root, MANIFEST, reject_hardlinks=True) != text:
            raise EngineError("stale_selection", "The project declaration changed during selection", address=address)
        write_text(root, MANIFEST, updated)
        return {"address": address, "previous": previous, "ref": ref, "status": "selected"}
