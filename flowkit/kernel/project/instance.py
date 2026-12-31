"""The instance file ``instance.yaml``, format 1, and its fit to the extension."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Mapping

from ..errors import KernelError
from ..extensions.assemblies import parse_section, used_assemblies
from ..extensions.contracts import declared_settings
from ..extensions.manifest import parse_external, parse_note_type
from ..extensions.model import Extension
from ..fields import boolean, distinct_names, fields, is_local_name, mapping, name, string
from ..io import yaml
from ..io.files import read_text
from ..io.paths import join
from ..schema import validate
from .locations import Locations, TextSource, parse_text_source

FORMAT = 1
INSTANCE_FILE = "instance.yaml"
_KEYS = ("format", "extension", "description", "project", "rules", "settings", "extensions", "places", "state",
         "skills", "types")
_FACTS = ("code", "docs", "rules")
_PLACES = ("state", "archive")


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
    """What an instance changes in one skill."""

    enabled: bool = True
    add: TextSource | None = None
    replace: Mapping[str, dict] = field(default_factory=dict)
    use: Mapping[str, str] = field(default_factory=dict)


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


def _skill_rules(value: object, label: str) -> SkillRules:
    if type(value) is bool:
        return SkillRules(enabled=value)
    node = fields(mapping(value, label), ("add", "replace", "use"), label)
    return SkillRules(
        add=parse_text_source(node["add"], f"{label} add") if "add" in node else None,
        replace={key: _replacement(section, f"{label} replace {key}")
                 for key, section in mapping(node.get("replace"), f"{label} replace").items()},
        use={name(alias, f"{label} use"): _route_target(target, f"{label} use {alias}")
             for alias, target in mapping(node.get("use"), f"{label} use").items()})


def parse_instance(text: str, source: str = INSTANCE_FILE) -> InstanceConfig:
    """Validate the text of ``instance.yaml`` by itself, without its extension."""
    data = yaml.load(text, source=source)
    if type(data.get("format")) is not int or data["format"] != FORMAT:
        raise KernelError("invalid_instance", f"{source} must declare format: {FORMAT}.", field="format")
    fields(data, _KEYS, source, required=("extension",))
    project = fields(mapping(data.get("project"), "project"), _FACTS, "project")
    places = fields(mapping(data.get("places"), "places"), _PLACES, "places")
    return InstanceConfig(
        extension=name(data["extension"], "extension"),
        description=string(data["description"], "description") if "description" in data else None,
        project={key: string(value, f"project {key}") for key, value in project.items()},
        rules=parse_text_source(data["rules"], "rules") if "rules" in data else None,
        settings=mapping(data.get("settings"), "settings"),
        visibility=_visibility(data.get("extensions", "all")),
        places={key: string(places.get(key, key), f"places {key}") for key in _PLACES},
        state={name(key, "state part"): boolean(value, f"state {key}")
               for key, value in mapping(data.get("state"), "state").items()},
        skills={name(key, "skill"): _skill_rules(value, f"skills {key}")
                for key, value in mapping(data.get("skills"), "skills").items()},
        types={name(key, "type name"): parse_note_type(value, f"types {key}")
               for key, value in mapping(data.get("types"), "types").items()})


def read_instance_text(root: Path, path: str) -> str:
    """Read ``instance.yaml`` of the instance folder ``path``."""
    return read_text(root, join(path, INSTANCE_FILE), reject_hardlinks=True)


def load_instance(root: Path, path: str) -> InstanceConfig:
    """Read and validate ``instance.yaml`` of the instance folder ``path``."""
    return parse_instance(read_instance_text(root, path), join(path, INSTANCE_FILE))


def new_instance(extension: str) -> str:
    """The text of ``instance.yaml`` for a newly connected folder."""
    return yaml.dump({"format": FORMAT, "extension": extension})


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


def resolve_places(config: InstanceConfig, path: str, locations: Locations) -> dict[str, Path]:
    """Return the state and archive folders. They may not exist yet."""
    folder = locations.root / path
    places = {key: locations.resolve(path, value, f"places {key}") for key, value in config.places.items()}
    for key, place in places.items():
        if folder.is_relative_to(place):
            raise KernelError("invalid_instance", f"places {key} cannot contain the instance itself.", field="places")
    if places["state"] == places["archive"]:
        raise KernelError("invalid_instance", "state and archive need different places.", field="places")
    return places


def check_settings(config: InstanceConfig, extension: Extension, core: Extension) -> None:
    """Check that every setting is declared and matches the contract of each skill using it."""
    declared = declared_settings(extension, core)
    for setting, value in config.settings.items():
        if setting not in declared:
            raise KernelError("unknown_setting", f"No skill of {extension.id} has the setting {setting!r}.",
                              setting=setting, known=sorted(declared))
        for schema, _ in declared[setting].values():
            validate(schema, value, label=f"setting {setting}")


def check_instance(config: InstanceConfig, path: str, extension: Extension, core: Extension,
                   locations: Locations) -> None:
    """Check that the local rules of an instance fit its extension and that their files exist."""
    manifest = extension.manifest
    _known(config.state, manifest["state"], "state part", extension)
    _known(config.skills, manifest["skills"], "skill", extension)
    check_settings(config, extension, core)
    if config.rules is not None:
        locations.read(path, config.rules, "rules")
    for skill, rules in config.skills.items():
        _check_skill_rules(rules, skill, path, extension, core, locations)
    owners = manifest["types"].keys() | core.manifest["types"].keys()
    repeated = sorted(config.types.keys() & owners)
    if repeated:
        raise KernelError("invalid_instance", f"The extension or Core already defines types: {', '.join(repeated)}.",
                          field="types", names=repeated)
    for key, node in config.types.items():
        if "template" in node:
            locations.existing(path, node["template"], f"types {key} template", directory=False)
        rule = node.get("on_change")
        if isinstance(rule, dict) and "operation" in rule:
            _known((rule["operation"],), extension.operations, "operation", extension)


def _known(used: Any, declared: Mapping[str, Any], kind: str, extension: Extension) -> None:
    unknown = sorted(set(used) - declared.keys())
    if unknown:
        raise KernelError("invalid_instance", f"{extension.id} has no {kind} {', '.join(unknown)}.",
                          names=unknown, known=sorted(declared))


def _check_skill_rules(rules: SkillRules, skill: str, path: str, extension: Extension, core: Extension,
                       locations: Locations) -> None:
    label = f"skills {skill}"
    declared = extension.manifest["skills"][skill]
    if rules.add is not None:
        locations.read(path, rules.add, f"{label} add")
    if rules.replace:
        used = used_assemblies(extension, declared["instructions"], core, label)
        for assembly, section in rules.replace.items():
            if assembly not in used:
                raise KernelError("invalid_replacement", f"Skill {skill} does not use an assembly {assembly!r}.",
                                  field=f"{label} replace", assembly=assembly, used=sorted(used))
            if "file" in section:
                locations.read(path, TextSource(file=section["file"]), f"{label} replace {assembly}")
            elif "assemble" in section:
                used_assemblies(extension, section, core, f"{label} replace {assembly}")
    repeated = sorted(rules.use.keys() & declared["use"].keys())
    if repeated:
        raise KernelError("invalid_use", f"Skill {skill} already uses the names {', '.join(repeated)}.",
                          field=f"{label} use", names=repeated)
