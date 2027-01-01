"""The configuration of an instance in effect, where each part of it comes from, and what is wrong with it."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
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
from ..project.user_rules import UserRules, UserRulesFile
from .bindings import instruction_layers
from .parts import Owner
from .routing import Extensions, Router, instance_skill_rules, skill_rules, user_skill_rules
from .sources import Sources

LOCAL, EXTENSION, DEFAULT = INSTANCE_FILE, "extension", "default"


def describe_rules(project: Project, instance: Instance, extensions: Extensions) -> dict[str, Any]:
    """Describe the configuration of an instance with the origin of every part."""
    config, extension = instance.config, instance.extension
    user = extensions.user_rules(extension)
    owner = Owner(extension, instance, user)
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
        "skills": {skill: _skill(owner, skill) for skill in extension.manifest["skills"]},
    }
    if user is not None:
        described["extension_rules"] = user.describe()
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


def _text(source: TextSource, origin: str = LOCAL) -> dict[str, Any]:
    return {**({"file": source.file} if source.file is not None else {"text": source.text}), "from": origin}


def _settings(project: Project, instance: Instance) -> dict[str, Any]:
    own = instance.config.settings
    return {setting: {**({"value": own[setting], "from": LOCAL} if setting in own else {"from": EXTENSION}),
                      "defaults": {skill: default for skill, (_, default) in skills.items()}}
            for setting, skills in declared_settings(instance.extension, project.core).items()}


def _skill(owner: Owner, skill: str) -> dict[str, Any]:
    user, local = user_skill_rules(owner, skill), instance_skill_rules(owner, skill)
    origin = str(owner.user_rules.path) if owner.user_rules else ""
    routes: dict[str, Any] = {alias: {"target": route["target"], "from": EXTENSION}
                              for alias, route in owner.extension.manifest["skills"][skill]["use"].items()}
    replacements: dict[str, Any] = {}
    for rules, source in ((user, origin), (local, LOCAL)):
        replacements.update({name: {**section, "from": source} for name, section in rules.replace.items()})
        routes.update({alias: {"target": target, "from": source} for alias, target in rules.use.items()})
    enabled = skill_rules(owner, skill).enabled
    result: dict[str, Any] = {"enabled": enabled}
    if not enabled or user.switch is not None:
        result["from"] = LOCAL if local.switch is not None else origin
    if local.add is not None:
        result["add"] = _text(local.add)
    if user.add is not None:
        result["user_add"] = _text(user.add, origin)
    if replacements:
        result["replace"] = replacements
    if routes:
        result["use"] = routes
    return result


def check_rules(project: Project, address: str, store: ExtensionStore, approvals: Approvals,
                user_config: Path) -> tuple[list[KernelError], list[KernelError], Path | None]:
    """Check local and user rules, reporting errors, warnings and the user rules file."""
    path = project.path_of(address)
    problems: list[KernelError] = []
    user_path = None
    try:
        config, problems = read_instance(read_instance_text(project.root, path), join(path, INSTANCE_FILE))
        if config is None:
            return problems, [], user_path
        user_file = UserRulesFile(user_config, config.extension)
        user_path = user_file.path
        extension = load_declared(config.extension, project.root, project.config, store, approvals)
    except KernelError as exc:
        return [*problems, exc], [], user_path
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
    extensions = Extensions(assumed, store, approvals, user_config)
    user: UserRules | None = None
    try:
        user = extensions.user_rules(extension)
    except KernelError as exc:
        problems.append(exc)
        extensions = Extensions(assumed, store, approvals)
    router = Router(assumed, extensions)
    complete = not problems
    owner = Owner(extension, candidate, user)
    sources = Sources(assumed, approvals)
    for skill in extension.manifest["skills"]:
        if skill in config.skills or (user is not None and skill in user.skills):
            if skill_rules(owner, skill).enabled:
                problems += _skill_problems(router, owner, skill, sources, texts=complete)
    problems += instance_rule_problems(config, extension, project.core)
    return problems, warnings, user_path


def _skill_problems(router: Router, owner: Owner, skill: str, sources: Sources, *,
                    texts: bool) -> list[KernelError]:
    """Follow attached routes and, once everything else is right, fill their texts."""
    found = []
    try:
        if texts:
            target = router.resolve(f"{owner.address}.{skill}")
            for layer in instruction_layers(target, sources, additions=(), include_rules=False):
                for part in layer.parts:
                    if part.template:
                        check_template(part.text, target.inputs.schema, f"skills {skill}: {part.name}")
    except KernelError as exc:
        found.append(exc)
    local = instance_skill_rules(owner, skill)
    for alias in skill_rules(owner, skill).use:
        try:
            router.resolve(f"{owner.address}.{skill}.{alias}")
        except KernelError as exc:
            details = dict(exc.details)
            if alias not in local.use and owner.user_rules is not None:
                details["source"] = str(owner.user_rules.path)
            found.append(KernelError(exc.code, f"skills {skill} use {alias}: {exc.message}", **details))
    return found
