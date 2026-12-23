"""Resolve named context fragments and preserve their declaration order."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from flowkit.engine.model import EngineError, Instance, Project


@dataclass
class Part:
    name: str
    text: str
    source: str
    state_fields: tuple[str, ...] = ()


@dataclass
class _Scope:
    instance: Instance
    local: bool
    names: dict
    parent: "_Scope | None" = None
    used: set[str] = field(default_factory=set)


_NAME = re.compile(r"[a-z][a-z0-9_-]*\Z")
# Bound recursive groups and repeated references before they exhaust the process.
_MAX_DEPTH = 96
_MAX_REFERENCES = 4096
_BUILTINS = {
    "instance.metadata",
    "project.description",
    "project.instructions",
    "project.code",
    "project.documentation",
    "space.description",
    "space.instructions",
}


class _Expander:
    def __init__(self, instance: Instance, project: Project | None, where: str,
                 overrides: dict | None, *, validate_unused: bool = False):
        self.instance = instance
        self.project = project
        self.files: dict[tuple, str] = {}
        self.state_schema: dict | None = None
        self.where = where
        self.validate_unused = validate_unused
        self.stack: list[tuple[tuple, str]] = []
        self.replacing: list[tuple[str, str]] = []
        self.visits = 0
        adjustments = {} if overrides is None else overrides
        if not isinstance(adjustments, dict) or set(adjustments) - {"replace", "append"}:
            self.fail("invalid_assembly", "Invalid context adjustments")
        self.replace = adjustments.get("replace", {})
        self.append = adjustments.get("append", [])
        if not isinstance(self.replace, dict):
            self.fail("invalid_replacement", "replace must map names to names")
        for before, after in self.replace.items():
            self.check_reference(before)
            self.check_reference(after)
        self.check_list(self.append)
        self.matches = dict.fromkeys(self.replace, 0)

    def fail(self, code, message, **details):
        raise EngineError(code, f"{self.where}: {message}", where=self.where, **details)

    def check_reference(self, name):
        if not isinstance(name, str) or not (
            _NAME.fullmatch(name)
            or name in _BUILTINS
            or (name.startswith(("core.", "use.")) and _NAME.fullmatch(name.split(".", 1)[1]))
        ):
            self.fail("invalid_assembly", f"Invalid assembly reference {name!r}", reference=name)

    def check_list(self, names):
        if not isinstance(names, list):
            self.fail("invalid_assembly", "assemble or append must be a list of names")
        for name in names:
            self.check_reference(name)

    def lookup(self, scope, name):
        instance = scope.instance
        current = scope
        while current is not None:
            if name in current.names:
                current.used.add(name)
                return current.names[name], current.local
            current = current.parent
        mounted = instance.config.get("assemblies", {})
        packaged = instance.package.manifest.get("assemblies", {})
        if name in mounted and name in packaged:
            self.fail("ambiguous_assembly", f"Assembly {name!r} exists in the package and instance",
                      reference=name)
        if name in mounted:
            return mounted[name], True
        if name in packaged:
            return packaged[name], False
        self.fail("unknown_assembly", f"Unknown assembly {name!r}", reference=name)

    def core(self, reference):
        candidates = [i for i in self.project.instances.values()
                      if i.package.ref.startswith("core@")]
        named = self.project.instances.get("core")
        if named in candidates:
            return named
        if len(candidates) == 1:
            return candidates[0]
        self.fail("ambiguous_assembly" if candidates else "unknown_assembly",
                  "Core assembly requires a uniquely selected Core instance",
                  reference=reference)

    def reference(self, scope, name, *, replace=True, allow_use=False):
        self.check_reference(name)
        self.visits += 1
        if self.visits > _MAX_REFERENCES or len(self.stack) >= _MAX_DEPTH:
            self.fail("assembly_limit", "Assembly reference count or depth exceeds the expansion limit",
                      reference=name, max_references=_MAX_REFERENCES, max_depth=_MAX_DEPTH)
        replacement_key = (scope.instance.address, name)
        if replacement_key in self.replacing:
            chain = [item[1] for item in self.replacing] + [item[1] for item in self.stack] + [name]
            self.fail("assembly_cycle", f"Recursive replacement reference: {' -> '.join(chain)}",
                      reference=name, chain=chain)
        if replace and name in self.replace:
            self.matches[name] += 1
            # Verify the original declaration, even when its text is replaced.
            if _NAME.fullmatch(name):
                self.lookup(scope, name)
            self.replacing.append(replacement_key)
            try:
                return self.reference(scope, self.replace[name], replace=False)
            finally:
                self.replacing.pop()

        if name.startswith("use."):
            if not allow_use or name[4:] not in scope.instance.config.get("use", {}):
                self.fail("unknown_assembly", f"Use marker {name!r} is not a configured append",
                          reference=name)
            return [Part(name, "", name)]
        if name in _BUILTINS:
            return self.builtin(scope.instance, name)

        if name.startswith("core."):
            if self.project is None:
                if scope.instance.package.ref.startswith("core@"):
                    scope = _Scope(scope.instance, False, {})
                else:
                    return []
            else:
                scope = _Scope(self.core(name), False, {})
            lookup_name = name[5:]
        else:
            lookup_name = name
        spec, local = self.lookup(scope, lookup_name)
        key = (scope.instance.address, id(spec))
        if key in [item[0] for item in self.stack]:
            chain = [item[1] for item in self.stack] + [name]
            self.fail("assembly_cycle", f"Recursive assembly reference: {' -> '.join(chain)}",
                      reference=name, chain=chain)
        self.stack.append((key, name))
        try:
            return self.section(scope, spec, name, local, replace=replace, required=True)
        finally:
            self.stack.pop()

    def section(self, scope, spec, name, local, *, replace=True, required=False):
        if not isinstance(spec, dict):
            self.fail("invalid_assembly", f"Assembly {name!r} must be a mapping", reference=name)
        if not spec and not required:
            return []
        selectors = set(spec) & {"text", "file", "assemble", "state_fields"}
        if len(selectors) != 1:
            self.fail("invalid_assembly", f"Assembly {name!r} must contain one of text, file, assemble or state_fields",
                      reference=name)
        selector = next(iter(selectors))
        value = spec[selector]
        names = {key: item for key, item in spec.items() if key != selector}
        if selector == "assemble":
            self.check_list(value)
            for key, definition in names.items():
                if not isinstance(key, str) or not _NAME.fullmatch(key) or not isinstance(definition, dict):
                    self.fail("invalid_assembly", f"Invalid local assembly declaration {key!r}",
                              reference=key)
            nested = _Scope(scope.instance, local, names, scope)
            parts = []
            for item in value:
                parts.extend(self.reference(nested, item, replace=replace))
            # Static package validation also checks unused local declarations,
            # including their files and reference graph.
            if self.validate_unused:
                for key in names:
                    if key not in nested.used:
                        self.reference(nested, key, replace=False)
            return parts
        origin = "project" if local else f"package:{scope.instance.package.ref}"
        if selector == "state_fields":
            if names:
                self.fail("invalid_assembly", f"Assembly {name!r} must contain only state_fields",
                          reference=name)
            return [self.state_part(scope.instance, name, origin, value)]
        if names or not isinstance(value, str):
            self.fail("invalid_assembly", f"Assembly {name!r} must contain a string {selector}",
                      reference=name)
        if selector == "text":
            return [Part(name, value, f"{origin}:{name}")]
        if local and self.project is None:
            return []
        content = self.read_file(scope.instance, value, name, local=local)
        return [Part(name, content, f"{origin}:{value}")]

    def state_part(self, instance, name, origin, value):
        from flowkit.engine.packages import schema_for

        if instance is not self.instance:
            self.fail("invalid_assembly", "A state selector cannot refer to another instance",
                      reference=name)
        if (not isinstance(value, list) or not value
                or any(not isinstance(item, str) or not item for item in value)
                or len(set(value)) != len(value)):
            self.fail("invalid_assembly", "state_fields must be a nonempty list of distinct property names",
                      reference=name)
        if "state" not in instance.package.manifest:
            self.fail("invalid_assembly", "state_fields requires a declared state schema", reference=name)
        if self.state_schema is None:
            try:
                self.state_schema, _ = schema_for(instance.package, instance.package.manifest["state"])
            except EngineError as error:
                self.fail("invalid_assembly", f"Invalid state selector schema: {error.message}", reference=name)
        properties = self.state_schema.get("properties", {})
        missing = [item for item in value if item not in properties]
        if missing:
            self.fail("invalid_assembly", "state_fields selects undeclared state properties",
                      reference=name, fields=missing)
        return Part(name, "", f"{origin}:{name}", tuple(value))

    def read_file(self, instance, path, name, *, local, external=False):
        from flowkit.engine.packages import read_package, read_project

        package = instance.package
        # The external flag keeps approved reads separate from ordinary project
        # reads. This cache lasts only for this expansion, including its checks.
        if local:
            key = ("project", self.project.root, path, external)
        else:
            key = ("package", package.ref, package.digest, package.root, path)
        if key not in self.files:
            try:
                self.files[key] = (read_project(self.project, path, external=external) if local
                                   else read_package(package, path))
            except EngineError as error:
                details = {**error.details, "reference": name}
                self.fail(error.code, error.message, **details)
        return self.files[key]

    def builtin(self, instance, name):
        if self.project is None:
            return []
        category, field = name.split(".", 1)
        if category == "instance":
            lines = [f"Instance: {instance.address}", f"Package: {instance.package.ref}"]
            if instance.package.manifest.get("process"):
                lines.append(f"Process: {instance.package.manifest['process']}")
            for key in ("name", "description"):
                if instance.config.get(key):
                    lines.append(instance.config[key])
            return [Part(name, "\n".join(lines), name)]
        if category == "space":
            content = instance.space.get(field)
            return [Part(name, content, name)] if content else []

        value = instance.config.get("project", {}).get(field)
        if not value:
            return []
        if field in {"code", "documentation"}:
            return [Part(name, f"Project {field}: {value}", name)]
        content = self.read_file(instance, value, name, local=True, external=True)
        return [Part(name, content, f"{name}:{value}")]


def expand(
    instance: Instance,
    sections: list[dict],
    *,
    project: Project | None = None,
    where: str,
    overrides: dict | None = None,
    local: bool = False,
) -> list[Part]:
    """Expand ordered sections, then append fragments selected by an instance."""
    expander = _Expander(instance, project, where, overrides,
                         validate_unused=project is None)
    scope = _Scope(instance, local, {})
    parts = []
    for index, section in enumerate(sections or []):
        if section is not None:
            parts.extend(expander.section(scope, section, f"{where}[{index}]", local))
    for name, count in expander.matches.items():
        if count != 1:
            expander.fail("invalid_replacement", f"Replacement {name!r} matches {count} positions",
                          reference=name, matches=count)
    for name in expander.append:
        parts.extend(expander.reference(scope, name, replace=False, allow_use=True))
    return parts


def validate_assemblies(instance: Instance, project: Project | None = None) -> None:
    """Check all declared assembly names, including those unused by a skill."""
    where = f"{instance.address or instance.package.ref}.assemblies"
    for definitions in (instance.package.manifest.get("assemblies", {}),
                        instance.config.get("assemblies", {})):
        if not isinstance(definitions, dict):
            raise EngineError("invalid_assembly", f"{where}: assemblies must be a mapping", where=where)
    names = list(instance.package.manifest.get("assemblies", {}))
    names.extend(instance.config.get("assemblies", {}))
    expander = _Expander(instance, project, where, None, validate_unused=True)
    scope = _Scope(instance, False, {})
    for name in names:
        if not isinstance(name, str) or not _NAME.fullmatch(name):
            expander.fail("invalid_assembly", f"Invalid assembly name {name!r}", reference=name)
        expander.reference(scope, name)
