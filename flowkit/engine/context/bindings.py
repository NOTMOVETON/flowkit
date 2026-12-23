"""Bind a package's reusable sections to one selected instance and route."""

from __future__ import annotations

from ..model import EngineError, Instance, Package, Project
from .document import render_part
from .parts import Part, expand, validate_assemblies
from .routing import ResolvedSkill, Routes, normalize_uses


def method_parts(project: Project | None, target: ResolvedSkill) -> list[Part]:
    """Use the package method, additions for this use and the exact instance patch."""
    instance = target.instance
    sections = [target.skill["instructions"]]
    if "instructions" in target.edge:
        sections.append(target.edge["instructions"])
    return expand(
        instance, sections, project=project, where=f"{target.address}.instructions",
        overrides=instance.config.get("instructions", {}).get(target.path),
    )


def delegated_parts(project: Project | None, target: ResolvedSkill) -> list[Part]:
    instance = target.instance
    context = target.skill.get("delegation", {}).get("context", {})
    local = instance.config.get("delegation", {}).get("context", {})
    parts = expand(
        instance, [context], project=project, where=f"{target.address}.delegation.context",
        overrides=local.get(target.path),
    )
    if any(part.name.startswith("use.") for part in parts):
        raise EngineError("invalid_assembly", "Expose a use in instructions, outside delegation.context.",
                          address=target.address)
    return parts


def _public(parts: list[Part], where: str) -> list[Part]:
    """A public contract must remain independent of private instance state."""
    for part in parts:
        if part.state_fields:
            raise EngineError(
                "invalid_assembly", "State fields cannot appear in a contract or caller guidance.",
                where=where, reference=part.name,
            )
    return parts


def explanations(
    project: Project | None, instance: Instance, contract: dict, where: str,
) -> list[Part]:
    """The original mapping remains available to the schema source reader."""
    section = {key: value for key, value in contract.items() if key != "schema"}
    if section and "assemble" not in section:
        raise EngineError("invalid_assembly", "Contract explanations require assemble.", where=where)
    return _public(expand(instance, [section], project=project, where=where), where)


def caller_parts(
    project: Project | None, instance: Instance, edge: dict, where: str, *, local: bool,
) -> list[Part]:
    parts = expand(
        instance, [{"assemble": edge.get("assemble", [])}], project=project,
        where=where, local=local,
    )
    return _public(parts, where)


def _validate_contracts(
    instance: Instance, declaration: dict, where: str, project: Project | None,
) -> None:
    for label in ("inputs", "outputs"):
        explanations(project, instance, declaration[label], f"{where}.{label}")


def _validate_templates(lookup: Project, target: ResolvedSkill, parts: list[Part]) -> None:
    for part in parts:
        if "{{" in part.text:
            render_part(lookup, part, None, target.input_schema)


def _check_bound_parts(
    instance: Instance, routes: Routes, project: Project | None,
) -> None:
    """Check individual methods and edges. A reciprocal use need not recurse."""
    manifest = instance.package.manifest
    validate_assemblies(instance, project)
    for name, operation in manifest.get("operations", {}).items():
        _validate_contracts(instance, operation, f"{instance.address}.{name}", project)

    for name, skill in manifest.get("skills", {}).items():
        address = f"{instance.address}.{name}"
        if not skill["instructions"]:
            raise EngineError("invalid_assembly", "Declare an instruction source.", address=address)
        _validate_contracts(instance, skill, address, project)
        candidate = routes.resolve(address)
        _validate_templates(routes.project, candidate, method_parts(project, candidate))
        _validate_templates(routes.project, candidate, delegated_parts(project, candidate))

        operations = skill.get("operations", [])
        for operation in operations:
            if not isinstance(operation, str) or operation not in manifest.get("operations", {}):
                raise EngineError("unknown_operation", "Unknown operation in this skill.",
                                  address=address, operation=operation)
        if len(operations) != len(set(operations)):
            raise EngineError("invalid_assembly", "Duplicate operation in this skill.", address=address)

        for alias, edge in normalize_uses(skill.get("use"), address).items():
            route = f"{address}.{alias}"
            guidance = caller_parts(project, instance, edge, route, local=False)
            _validate_templates(routes.project, candidate, guidance)
            selected = routes.resolve(route)
            _validate_templates(routes.project, selected, method_parts(project, selected))


def validate_manifest(package: Package) -> None:
    """Package references must stand alone. Project sources bind on mounting."""
    instance = Instance(package.manifest["id"], package, {})
    lookup = Project(package.root, {}, {instance.address: instance})
    _check_bound_parts(instance, Routes(lookup), None)


def validate_project(project: Project) -> None:
    """Check scoped links and every adjusted path before a project can be used."""
    routes = Routes(project)
    for instance in project.instances.values():
        instructions = instance.config.get("instructions", {})
        contexts = instance.config.get("delegation", {}).get("context", {})
        for patches in (instructions, contexts):
            for path, patch in patches.items():
                if not isinstance(patch, dict):
                    raise EngineError("invalid_assembly", "Expected a local adjustment mapping.",
                                      address=f"{instance.address}.{path}")
        for alias, edge in normalize_uses(instance.config.get("use"), instance.address).items():
            where = f"{instance.address}.use.{alias}"
            if set(edge) - {"target", "assemble"}:
                raise EngineError("invalid_use", "An instance link accepts target and assemble.", where=where)
            routes.resolve(edge["target"])
            caller_parts(project, instance, edge, where, local=True)

        _check_bound_parts(instance, routes, project)
        for path in instructions.keys() | contexts.keys():
            address = f"{instance.address}.{path}"
            target = routes.resolve(address)
            if target.instance is not instance or target.path != path:
                raise EngineError("invalid_use", "Adjust the selected instance's local route.",
                                  address=address)
            method = method_parts(project, target)
            _validate_templates(project, target, method)
            for part in method:
                if part.name.startswith("use."):
                    alias = part.name[4:]
                    routes.resolve(f"{address}.{alias}")
                    edge = instance.config["use"][alias]
                    guidance = caller_parts(project, instance, edge, address, local=True)
                    _validate_templates(project, target, guidance)
            _validate_templates(project, target, delegated_parts(project, target))
