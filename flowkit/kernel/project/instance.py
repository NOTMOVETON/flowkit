"""The instance file ``instance.yaml``, format 1, and its fit to the extension."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any, Callable, Iterator, Literal, Mapping, TypeVar

from ..errors import KernelError
from ..extensions.assemblies import parse_section, used_assemblies
from ..extensions.checks import RuleInputChecks
from ..extensions.contracts import declared_settings
from ..extensions.manifest import parse_external, parse_note_type
from ..extensions.model import Extension
from ..fields import boolean, distinct_names, fields, is_local_name, mapping, name, string
from ..io import yaml
from ..io.files import read_text
from ..io.paths import PRIVATE_FOLDERS, join, secret_name
from ..schema import validate
from .locations import Locations, TextSource, parse_text_source

FORMAT = 1
INSTANCE_FILE = "instance.yaml"
_KEYS = ("format", "extension", "description", "project", "rules", "settings", "extensions", "places", "state",
         "skills", "types", "secrets")
_FACTS = ("code", "docs", "rules")
_PLACES = ("state", "archive")
T = TypeVar("T")


@dataclass(frozen=True)
class Visibility:
    """Which other extensions can be used from an instance."""

    mode: Literal["all", "none", "only", "except"] = "all"
    ids: frozenset[str] = frozenset()

    def allows(self, extension_id: str) -> bool:
        """Apply the rule to one extension."""
        if self.mode in ("only", "except"):
            return (extension_id in self.ids) == (self.mode == "only")
        return self.mode == "all"


@dataclass(frozen=True)
class SkillRules:
    """What one layer of rules changes in a skill."""

    switch: bool | None = None
    add: TextSource | None = None
    replace: Mapping[str, dict] = field(default_factory=dict)
    use: Mapping[str, str] = field(default_factory=dict)

    @property
    def enabled(self) -> bool:
        """Tell whether this layer allows the skill to be used."""
        return self.switch is not False


@dataclass(frozen=True)
class InstanceConfig:
    """The validated content of ``instance.yaml``; paths are kept as written."""

    extension: str
    description: str | None = None
    project: Mapping[str, str] = field(default_factory=dict)
    rules: TextSource | None = None
    settings: Mapping[str, Any] = field(default_factory=dict)
    visibility: Visibility = Visibility()
    places: Mapping[str, str] = field(default_factory=dict)
    state: Mapping[str, bool] = field(default_factory=dict)
    skills: Mapping[str, SkillRules] = field(default_factory=dict)
    types: Mapping[str, dict] = field(default_factory=dict)
    secrets: Mapping[str, str] = field(default_factory=dict)


def _visibility(value: object) -> Visibility:
    if value in ("all", "none"):
        return Visibility(value)  # type: ignore[arg-type]
    if isinstance(value, dict) and len(value) == 1 and (mode := next(iter(value))) in ("only", "except"):
        return Visibility(mode, frozenset(distinct_names(value[mode], f"extensions {mode}")))
    raise KernelError("invalid_instance", "extensions must be all, none, {only: [ids]} or {except: [ids]}.",
                      field="extensions")


def _replacement(value: object, label: str) -> dict[str, Any]:
    section = parse_section(value, label)
    # Extra names could shadow the extension's own assemblies without being noticed.
    if "state_fields" in section or len(section) != 1:
        raise KernelError("invalid_replacement", f"Use text, a file or assembly names in {label}.", field=label)
    return section


def _route_target(value: object, label: str) -> str:
    target = string(value, label)
    if parse_external(target) is None:
        parts = target.split(".")
        if len(parts) < 2 or not all(is_local_name(part) for part in parts):
            raise KernelError("invalid_use", f"{label} must be <address>.<skill> or ext:<extension>.<skill>.",
                              field=label, target=target)
    return target


def parse_skill_rules(value: object, label: str, *, strict: bool = False) -> SkillRules:
    """Read the skill changes of one instance or a set of user rules."""
    if type(value) is bool:
        return SkillRules(switch=value)
    if strict and value is None:
        raise KernelError("invalid_value", f"Expected a mapping or switch in {label}.", field=label)
    node = fields(mapping(value, label), ("add", "replace", "use"), label)
    if strict:
        for key in ("replace", "use"):
            if key in node and node[key] is None:
                raise KernelError("invalid_value", f"Expected a mapping in {label} {key}.", field=f"{label} {key}")
    return SkillRules(
        add=parse_text_source(node["add"], f"{label} add") if "add" in node else None,
        replace={key: _replacement(section, f"{label} replace {key}")
                 for key, section in mapping(node.get("replace"), f"{label} replace").items()},
        use={name(alias, f"{label} use"): _route_target(target, f"{label} use {alias}")
             for alias, target in mapping(node.get("use"), f"{label} use").items()})


class _Reader:
    """Read parts of a file one by one and collect what is wrong with each."""

    def __init__(self) -> None:
        self.problems: list[KernelError] = []

    def take(self, read: Callable[[], T], default: T) -> T:
        """Return what ``read`` gives, or the default when that part is malformed."""
        try:
            return read()
        except KernelError as exc:
            self.problems.append(exc)
            return default

    def each(self, data: Mapping[str, Any], group: str, kind: str, read: Callable[[object, str], T]) -> dict[str, T]:
        """Read the well formed entries of a mapping."""
        entries = self.take(lambda: mapping(data.get(group), group), {})
        found = [self.take(lambda: {name(key, kind): read(value, f"{group} {key}")}, {})
                 for key, value in entries.items()]
        return {key: value for entry in found for key, value in entry.items()}


def read_instance(text: str, source: str = INSTANCE_FILE) -> tuple[InstanceConfig | None, list[KernelError]]:
    """Read ``instance.yaml`` by itself, without its extension, and collect everything malformed in it.

    The configuration holds what could be read; it is ``None`` when not even the extension is known.
    """
    reader = _Reader()
    data = reader.take(lambda: yaml.load(text, source=source), None)
    if data is None:
        return None, reader.problems
    if type(data.get("format")) is not int or data["format"] != FORMAT:
        reader.problems.append(KernelError("invalid_instance", f"{source} must declare format: {FORMAT}.",
                                           field="format"))
    reader.take(lambda: fields(data, _KEYS, source, required=("extension",)), {})
    extension = reader.take(lambda: name(data["extension"], "extension"), "") if "extension" in data else ""
    if not extension:
        return None, reader.problems
    project = reader.take(lambda: fields(mapping(data.get("project"), "project"), _FACTS, "project"), {})
    places = reader.take(lambda: fields(mapping(data.get("places"), "places"), _PLACES, "places"), {})
    config = InstanceConfig(
        extension=extension,
        description=reader.take(lambda: string(data["description"], "description"), None)
        if "description" in data else None,
        project=reader.each({"project": project}, "project", "project", string),
        rules=reader.take(lambda: parse_text_source(data["rules"], "rules"), None) if "rules" in data else None,
        settings=reader.take(lambda: mapping(data.get("settings"), "settings"), {}),
        visibility=reader.take(lambda: _visibility(data.get("extensions", "all")), Visibility()),
        places={**{key: key for key in _PLACES}, **reader.each({"places": places}, "places", "place", string)},
        state=reader.each(data, "state", "state part", boolean),
        skills=reader.each(data, "skills", "skill", parse_skill_rules),
        types=reader.each(data, "types", "type name", parse_note_type),
        secrets=reader.each(data, "secrets", "secret", secret_name))
    return config, reader.problems


def parse_instance(text: str, source: str = INSTANCE_FILE) -> InstanceConfig:
    """Validate the text of ``instance.yaml`` by itself, without its extension."""
    config, problems = read_instance(text, source)
    if problems:
        raise problems[0]
    assert config is not None
    return config


def read_instance_text(root: Path, path: str) -> str:
    """Read ``instance.yaml`` of the instance folder ``path``."""
    return read_text(root, join(path, INSTANCE_FILE), reject_hardlinks=True)


def load_instance(root: Path, path: str) -> InstanceConfig:
    """Read and validate ``instance.yaml`` of the instance folder ``path``."""
    return parse_instance(read_instance_text(root, path), join(path, INSTANCE_FILE))


def new_instance(extension: str) -> str:
    """The text of ``instance.yaml`` for a newly connected folder."""
    return yaml.dump({"format": FORMAT, "extension": extension})


def set_description(text: str, description: str) -> str:
    """Say what the instance is for. Comments are kept."""
    def change(data: dict[str, Any]) -> None:
        data["description"] = string(description, "description")
    return yaml.edit(text, change, source=INSTANCE_FILE)


def set_setting(text: str, setting: str, value: Any) -> str:
    """Store a setting value, or remove it when ``value`` is ``None``. Comments are kept."""
    def change(data: dict[str, Any]) -> None:
        if value is not None:
            if not data.get("settings"):
                data["settings"] = {}
            data["settings"][setting] = value
        elif data.get("settings"):
            data["settings"].pop(setting, None)
            if not data["settings"]:
                del data["settings"]
    return yaml.edit(text, change, source=INSTANCE_FILE)


def set_routes(text: str, routes: Mapping[tuple[str, str], str], source: str = INSTANCE_FILE) -> str:
    """Give attached routes, named by skill and alias, other targets. Comments are kept."""
    def change(data: dict[str, Any]) -> None:
        for (skill, alias), target in routes.items():
            data["skills"][skill]["use"][alias] = target
    return yaml.edit(text, change, source=source)


def resolve_places(config: InstanceConfig, path: str, locations: Locations) -> dict[str, Path]:
    """Return the state and archive folders. They may not exist yet.

    A place lies below the instance folder or, approved, outside the project.
    """
    root, folder = locations.root, locations.root / path
    places = {key: locations.resolve(path, value, f"places {key}") for key, value in config.places.items()}
    for key, place in places.items():
        if folder.is_relative_to(place):
            raise KernelError("invalid_instance", f"places {key} cannot contain the instance itself.", field="places")
        if place.is_relative_to(root) and not place.is_relative_to(folder) or PRIVATE_FOLDERS & set(place.parts):
            raise KernelError("invalid_instance", f"places {key} must lie inside the instance folder or in an approved "
                              f"folder outside the project, and never in {' or '.join(sorted(PRIVATE_FOLDERS))}: "
                              f"{place}", field="places", path=str(place))
    if places["state"].is_relative_to(places["archive"]) or places["archive"].is_relative_to(places["state"]):
        raise KernelError("invalid_instance", "state and archive need separate places.", field="places")
    return places


def resolve_facts(config: InstanceConfig, path: str, locations: Locations) -> tuple[dict[str, Path],
                                                                                     list[KernelError]]:
    """Return the usable facts of ``project`` as absolute paths, and why the others cannot be used."""
    reader = _Reader()
    found = {key: reader.take(partial(locations.existing, path, value, f"project {key}", directory=key != "rules"),
                              None)
             for key, value in config.project.items()}
    return {key: place for key, place in found.items() if place is not None}, reader.problems


def check_settings(config: InstanceConfig, extension: Extension, core: Extension) -> None:
    """Check that every setting is declared and matches the contract of each skill using it."""
    for setting in config.settings:
        _check_setting(config, setting, extension, core)


def _check_setting(config: InstanceConfig, setting: str, extension: Extension, core: Extension) -> None:
    declared = declared_settings(extension, core)
    if setting not in declared:
        raise KernelError("unknown_setting", f"No skill of {extension.id} has the setting {setting!r}.",
                          setting=setting, known=sorted(declared))
    for schema, _ in declared[setting].values():
        validate(schema, config.settings[setting], label=f"setting {setting}")


def check_instance(config: InstanceConfig, path: str, extension: Extension, core: Extension,
                   locations: Locations) -> None:
    """Check that the local rules of an instance fit its extension and that their files exist."""
    for check in _checks(config, path, extension, core, locations):
        check()


def instance_problems(config: InstanceConfig, path: str, extension: Extension, core: Extension,
                      locations: Locations) -> list[KernelError]:
    """Return everything :func:`check_instance` refuses, not only the first."""
    reader = _Reader()
    for check in _checks(config, path, extension, core, locations):
        reader.take(check, None)
    return reader.problems


def instance_rule_problems(config: InstanceConfig, extension: Extension, core: Extension) -> list[KernelError]:
    """Check input names of local rule operations without making the instance fail to load."""
    checks = RuleInputChecks(core)
    found = []
    for key, node in config.types.items():
        rule = node.get("on_change")
        # A missing operation is already reported by _checks.
        if not isinstance(rule, dict) or (operation := rule.get("operation")) not in extension.operations:
            continue
        try:
            problem = checks.problem(extension, operation)
        except KernelError as exc:
            found.append(exc)
            continue
        if problem:
            message, fields = problem
            label = f"types {key} on_change"
            found.append(KernelError("invalid_instance", f"{label}: {message} Use a compatible operation or a hint.",
                                     field=label, operation=operation, fields=fields))
    return found


def _checks(config: InstanceConfig, path: str, extension: Extension, core: Extension,
            locations: Locations) -> Iterator[Callable[[], object]]:
    """Give the single checks in order. Each one raises what is wrong and depends on no other."""
    manifest = extension.manifest
    yield partial(_known, config.state, manifest["state"], "state part", extension)
    yield partial(_known, config.skills, manifest["skills"], "skill", extension)
    yield partial(_known, config.secrets, manifest["secrets"], "secret", extension)
    for setting in config.settings:
        yield partial(_check_setting, config, setting, extension, core)
    if config.rules is not None:
        yield partial(locations.read, path, config.rules, "rules")
    for skill, rules in config.skills.items():
        if skill in manifest["skills"]:
            yield from skill_rule_checks(rules, skill, extension, core, partial(locations.read, path))
    yield partial(_check_type_names, config, extension, core)
    for key, node in config.types.items():
        if "template" in node:
            yield partial(locations.existing, path, node["template"], f"types {key} template", directory=False)
        rule = node.get("on_change")
        if isinstance(rule, dict) and "operation" in rule:
            yield partial(_known, (rule["operation"],), extension.operations, "operation", extension)


def _known(used: Any, declared: Mapping[str, Any], kind: str, extension: Extension) -> None:
    unknown = sorted(set(used) - declared.keys())
    if unknown:
        raise KernelError("invalid_instance", f"{extension.id} has no {kind} {', '.join(unknown)}.",
                          names=unknown, known=sorted(declared))


def _check_type_names(config: InstanceConfig, extension: Extension, core: Extension) -> None:
    repeated = sorted(config.types.keys() & (extension.manifest["types"].keys() | core.manifest["types"].keys()))
    if repeated:
        raise KernelError("invalid_instance", f"The extension or Core already defines types: {', '.join(repeated)}.",
                          field="types", names=repeated)


def skill_rule_checks(rules: SkillRules, skill: str, extension: Extension, core: Extension,
                      read: Callable[[TextSource, str], str]) -> Iterator[Callable[[], object]]:
    """Give the independent checks of one skill's rules and their text sources."""
    label = f"skills {skill}"
    if rules.add is not None:
        yield partial(read, rules.add, f"{label} add")
    for assembly in rules.replace:
        yield partial(_check_replacement, rules, skill, assembly, extension, core, read)
    yield partial(_check_route_names, rules, skill, extension)


def _check_replacement(rules: SkillRules, skill: str, assembly: str, extension: Extension, core: Extension,
                       read: Callable[[TextSource, str], str]) -> None:
    label, section = f"skills {skill} replace", rules.replace[assembly]
    used = used_assemblies(extension, extension.manifest["skills"][skill]["instructions"], core, f"skills {skill}")
    if assembly not in used:
        raise KernelError("invalid_replacement", f"Skill {skill} does not use an assembly {assembly!r}.",
                          field=label, assembly=assembly, used=sorted(used))
    if "file" in section:
        read(TextSource(file=section["file"]), f"{label} {assembly}")
    elif "assemble" in section:
        used_assemblies(extension, section, core, f"{label} {assembly}")


def _check_route_names(rules: SkillRules, skill: str, extension: Extension) -> None:
    repeated = sorted(rules.use.keys() & extension.manifest["skills"][skill]["use"].keys())
    if repeated:
        raise KernelError("invalid_use", f"Skill {skill} already uses the names {', '.join(repeated)}.",
                          field=f"skills {skill} use", names=repeated)
