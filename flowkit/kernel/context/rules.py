"""The configuration of an instance in effect, where each part of it comes from, and what is wrong with it."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Mapping

from ..errors import KernelError
from ..extensions.approvals import Approvals
from ..extensions.contracts import declared_settings
from ..extensions.store import ExtensionStore
from ..extensions.templates import check_template
from ..io.paths import join
from ..project.instance import (
    INSTANCE_FILE, InstanceConfig, instance_problems, instance_rule_problems, read_instance, read_instance_text,
    resolve_facts, resolve_places,
)
from ..project.locations import Locations, TextSource
from ..project.tree import Instance, Project, load_declared
from .bindings import instruction_layers
from .routing import Extensions, Router
from .sources import Sources

LOCAL, EXTENSION, DEFAULT = INSTANCE_FILE, "extension", "default"


def describe_rules(project: Project, instance: Instance, extensions: Extensions) -> dict[str, Any]:
    """Describe the configuration of an instance with the origin of every part."""
    config, extension = instance.config, instance.extension
    described: dict[str, Any] = {
        "extension": extension.ref,
        "description": {"value": instance.description, "from": LOCAL if config.description else EXTENSION},
        "extensions": {"rule": _visibility(config), "from": DEFAULT if config.visibility.mode == "all" else LOCAL,
                       "visible": [item for item in extensions.ids() if project.visible(instance, item)]},
        "places": {key: {"path": str(place), "from": DEFAULT if config.places[key] == key else LOCAL}
                   for key, place in instance.places.items()},
        "settings": _settings(project, instance),
        "state": {part: _switch(config.state.get(part, True)) for part in extension.manifest["state"]},
        "secrets": {need: {"name": config.secrets.get(need, need), "from": LOCAL if need in config.secrets else DEFAULT}
                    for need in extension.manifest["secrets"]},
        "skills": {skill: _skill(instance, skill) for skill in extension.manifest["skills"]},
    }
    if config.rules is not None:
        described["rules"] = _text(config.rules)
    if config.project:
        described["project"] = {key: {"path": str(instance.facts.get(key, value)), "from": LOCAL,
                                      **({} if key in instance.facts else {"usable": False})}
                                for key, value in config.project.items()}
    if config.types:
        described["types"] = {key: {**node, "from": LOCAL} for key, node in config.types.items()}
    return {key: value for key, value in described.items() if value != {}}


def _switch(enabled: bool) -> dict[str, Any]:
    return {"enabled": True} if enabled else {"enabled": False, "from": LOCAL}


def _visibility(config: InstanceConfig) -> Any:
    rule = config.visibility
    return {rule.mode: sorted(rule.ids)} if rule.mode in ("only", "except") else rule.mode


def _text(source: TextSource) -> dict[str, Any]:
    return {**({"file": source.file} if source.file is not None else {"text": source.text}), "from": LOCAL}


def _settings(project: Project, instance: Instance) -> dict[str, Any]:
    own = instance.config.settings
    return {setting: {**({"value": own[setting], "from": LOCAL} if setting in own else {"from": EXTENSION}),
                      "defaults": {skill: default for skill, (_, default) in skills.items()}}
            for setting, skills in declared_settings(instance.extension, project.core).items()}


def _skill(instance: Instance, skill: str) -> dict[str, Any]:
    rules = instance.config.skills.get(skill)
    routes: dict[str, Any] = {alias: {"target": route["target"], "from": EXTENSION}
                              for alias, route in instance.extension.manifest["skills"][skill]["use"].items()}
    if rules is None:
        return {"enabled": True, **({"use": routes} if routes else {})}
    routes.update({alias: {"target": target, "from": LOCAL} for alias, target in rules.use.items()})
    return {**_switch(rules.enabled), **({"add": _text(rules.add)} if rules.add is not None else {}),
            **({"replace": {name: {**section, "from": LOCAL} for name, section in rules.replace.items()}}
               if rules.replace else {}),
            **({"use": routes} if routes else {})}


def check_rules(project: Project, address: str, store: ExtensionStore,
                approvals: Approvals) -> tuple[list[KernelError], list[KernelError]]:
    """Check ``instance.yaml`` of a connected instance, working or broken.

    Return everything that is wrong and, separately, the facts of ``project`` that cannot be used,
    which break nothing.
    """
    path = project.path_of(address)
    problems: list[KernelError] = []
    try:
        config, problems = read_instance(read_instance_text(project.root, path), join(path, INSTANCE_FILE))
        if config is None:
            return problems, []
        extension = load_declared(config.extension, project.root, project.config, store, approvals)
    except KernelError as exc:
        return [*problems, exc], []
    locations = Locations(project.root, approvals)
    places: Mapping[str, Any] = {}
    try:
        places = resolve_places(config, path, locations)
    except KernelError as exc:
        problems.append(exc)
    problems += instance_problems(config, path, extension, project.core, locations)
    facts, warnings = resolve_facts(config, path, locations)
    if not problems and address in project.broken and project.broken[address].error.code == "invalid_location":
        problems.append(project.broken[address].error)
    candidate = Instance(address, path, project.root / path, config, extension, places, facts, tuple(warnings))
    # What the instance refers to is looked at as if it worked already.
    assumed = replace(project, instances={**project.instances, address: candidate},
                      broken={key: item for key, item in project.broken.items() if key != address})
    router = Router(assumed, Extensions(assumed, store, approvals))
    complete = not problems
    for skill, rules in config.skills.items():
        if rules.enabled and skill in extension.manifest["skills"]:
            problems += _skill_problems(router, candidate, skill, Sources(assumed, approvals), texts=complete)
    return [*problems, *instance_rule_problems(config, extension, project.core)], warnings


def _skill_problems(router: Router, instance: Instance, skill: str, sources: Sources, *,
                    texts: bool) -> list[KernelError]:
    """Follow the routes an instance attached and, once everything else is right, fill its texts."""
    found = []
    try:
        if texts:
            target = router.resolve(f"{instance.address}.{skill}")
            for layer in instruction_layers(target, sources, additions=(), include_rules=False, assignment=None):
                for part in layer.parts:
                    if part.template:
                        check_template(part.text, target.inputs.schema, f"skills {skill}: {part.name}")
    except KernelError as exc:
        found.append(exc)
    for alias in instance.config.skills[skill].use:
        try:
            router.resolve(f"{instance.address}.{skill}.{alias}")
        except KernelError as exc:
            found.append(KernelError(exc.code, f"skills {skill} use {alias}: {exc.message}", **exc.details))
    return found
