"""Resolve explicit skill routes and their effective contracts."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import re

from ..model import EngineError, Instance, Project
from ..validation import validate


_NAME = re.compile(r"[a-z][a-z0-9_-]*\Z")
_USE_FIELDS = {"target", "instructions", "required_inputs", "assemble"}
_MAX_ROUTE_DEPTH = 100
_MAX_ROUTE_STEPS = 4096


@dataclass
class ResolvedSkill:
    address: str
    instance: Instance
    path: str
    name: str
    skill: dict
    input_schema: dict
    output_schema: dict
    required_inputs: list[str]
    edge: dict
    chain: tuple[Instance, ...]


def normalize_uses(uses: object, where: str) -> dict[str, dict]:
    """Normalize the list and mapping declarations without changing their order."""
    if uses is None:
        return {}
    if isinstance(uses, list):
        if any(not isinstance(alias, str) or not _NAME.fullmatch(alias) for alias in uses):
            raise EngineError("invalid_use", "Use aliases must be valid names", where=where)
        if len(uses) != len(set(uses)):
            raise EngineError("invalid_use", "Duplicate use alias", where=where)
        uses = {alias: {} for alias in uses}
    if not isinstance(uses, dict):
        raise EngineError("invalid_use", "Expected a list or mapping of uses", where=where)

    normalized = {}
    for alias, edge in uses.items():
        if not isinstance(alias, str) or not _NAME.fullmatch(alias):
            raise EngineError("invalid_use", "Invalid use alias", where=where, alias=alias)
        if not isinstance(edge, dict) or set(edge) - _USE_FIELDS:
            raise EngineError("invalid_use", "Invalid use declaration", where=where, alias=alias)
        target = edge.get("target", alias)
        if not isinstance(target, str) or not all(_NAME.fullmatch(part) for part in target.split(".")):
            raise EngineError("invalid_use", "Invalid use target", where=where, alias=alias)
        required = edge.get("required_inputs", [])
        if not isinstance(required, list) or any(not isinstance(field, str) for field in required):
            raise EngineError("invalid_use", "required_inputs must be a list of field names", where=where, alias=alias)
        if len(required) != len(set(required)):
            raise EngineError("invalid_use", "Duplicate required input", where=where, alias=alias)
        if "instructions" in edge and not isinstance(edge["instructions"], dict):
            raise EngineError("invalid_use", "Use instructions must be a mapping", where=where, alias=alias)
        assembly = edge.get("assemble", [])
        if not isinstance(assembly, list) or any(not isinstance(ref, str) or not ref for ref in assembly):
            raise EngineError("invalid_use", "Use assemble must be a list of references", where=where, alias=alias)
        normalized[alias] = {**edge, "target": target}
    return normalized


def split_address(project: Project, address: str) -> tuple[Instance, str]:
    """Find the longest instance prefix and return the remaining local address."""
    if not isinstance(address, str) or not all(_NAME.fullmatch(part) for part in address.split(".")):
        raise EngineError("invalid_address", "Expected a dotted skill address", address=address)
    prefix = max(
        (name for name in project.instances if address == name or address.startswith(name + ".")),
        key=len,
        default=None,
    )
    if prefix is None:
        raise EngineError("unknown_instance", f"No instance in {address}", address=address)
    return project.instances[prefix], address[len(prefix) + 1:]


def _skill(instance: Instance, name: str, address: str) -> dict:
    skill = instance.package.manifest.get("skills", {}).get(name)
    if skill is None:
        raise EngineError("unknown_skill", f"Unknown skill {name!r} in {instance.address}", address=address)
    return skill


def _external_use(instance: Instance, path: str, alias: str) -> dict | None:
    where = f"{instance.address}.{path}"
    patches = instance.config.get("instructions", {})
    if not isinstance(patches, dict):
        raise EngineError("invalid_use", "Expected instruction patches to be a mapping", where=where)
    patch = patches.get(path, {})
    if not isinstance(patch, dict) or not isinstance(patch.get("append", []), list):
        raise EngineError("invalid_use", "Invalid instruction patch", where=where)
    if f"use.{alias}" not in patch.get("append", []):
        return None
    uses = normalize_uses(instance.config.get("use"), instance.address)
    if alias not in uses:
        raise EngineError("invalid_use", f"Undefined use {alias!r}", where=f"{instance.address}.{path}")
    return uses[alias]


def _walk(
    project: Project, address: str, active: tuple[str, ...], chain: list[Instance],
) -> tuple[Instance, str, str, dict, dict]:
    if address in active:
        raise EngineError("route_cycle", f"Cyclic external use at {address}", chain=[*active, address])
    if len(active) >= _MAX_ROUTE_DEPTH or len(chain) >= _MAX_ROUTE_STEPS:
        raise EngineError("route_limit", "External use traversal exceeds the limit",
                          address=address, depth=len(active), visits=len(chain))
    instance, suffix = split_address(project, address)
    chain.append(instance)
    if not suffix:
        raise EngineError("unknown_skill", f"No skill selected in {address}", address=address)
    segments = suffix.split(".")
    if len(segments) > _MAX_ROUTE_STEPS:
        raise EngineError("route_limit", "The requested skill route is too long.",
                          address=address, maximum=_MAX_ROUTE_STEPS)
    name = path = segments[0]
    skill = _skill(instance, name, address)
    edge = {}
    for alias in segments[1:]:
        where = f"{instance.address}.{path}"
        local = normalize_uses(skill.get("use"), where).get(alias)
        external = _external_use(instance, path, alias)
        if local is not None and external is not None:
            raise EngineError("invalid_use", f"Ambiguous use {alias!r}", where=where)
        if external is not None:
            # The external caller's guidance has already been exposed on `where`.
            # Execute the target occurrence with its own local route and edge.
            instance, path, name, skill, edge = _walk(project, external["target"], (*active, address), chain)
        elif local is not None:
            edge = local
            name = edge["target"]
            path += "." + alias
            skill = _skill(instance, name, address)
        else:
            raise EngineError("unknown_skill", f"No use {alias!r} at {where}", address=address, where=where)
    return instance, path, name, skill, edge


class Routes:
    """Reuse a package's public schemas across mounts during one project validation."""

    def __init__(self, project: Project):
        self.project = project
        self.schemas: dict[tuple[int, str], tuple[dict, dict]] = {}

    def resolve(self, address: str) -> ResolvedSkill:
        from ..packages import schema_for

        chain: list[Instance] = []
        instance, path, name, skill, edge = _walk(self.project, address, (), chain)
        key = (id(instance.package), name)
        if key not in self.schemas:
            self.schemas[key] = (
                schema_for(instance.package, skill["inputs"])[0],
                schema_for(instance.package, skill["outputs"])[0],
            )
        inputs, outputs = self.schemas[key]
        required = list(edge.get("required_inputs", []))
        unknown = [field for field in required if field not in inputs.get("properties", {})]
        if unknown:
            raise EngineError("invalid_use", "Use requires undeclared input fields",
                              address=address, fields=unknown)
        effective = deepcopy(inputs)
        if required:
            effective["required"] = list(dict.fromkeys([*inputs.get("required", []), *required]))
        return ResolvedSkill(
            address, instance, path, name, skill, effective, outputs, required, edge, tuple(chain),
        )


def resolve(project: Project, address: str) -> ResolvedSkill:
    """Resolve only the uses actually traversed by an explicit skill address."""
    return Routes(project).resolve(address)


def validate_inputs(resolved: ResolvedSkill, inputs: object) -> None:
    validate(resolved.input_schema, inputs, label=f"{resolved.address} inputs")


def validate_outputs(resolved: ResolvedSkill, outputs: object) -> None:
    validate(resolved.output_schema, outputs, label=f"{resolved.address} outputs")
