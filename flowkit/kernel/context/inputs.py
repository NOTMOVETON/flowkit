"""Resolve the brief of a skill: values of the caller, of FlowKit and of settings."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Mapping, Sequence

from ..errors import KernelError
from ..project.tree import Instance
from ..schema import Contract, validate

Mode = Literal["human", "agent"]
Origin = Literal["caller", "system", "instance", "default"]


@dataclass(frozen=True)
class Brief:
    """Resolved values with the origin of each, and the required fields nobody supplied."""

    values: dict[str, Any]
    origins: dict[str, Origin]
    missing: tuple[str, ...] = ()

    def of(self, origin: Origin) -> dict[str, Any]:
        """The values that came from one origin."""
        return {name: value for name, value in self.values.items() if self.origins[name] == origin}


def system_values(root: Path, instance: Instance | None, caller: Instance | None, mode: Mode) -> dict[str, str]:
    """Compute every system source that has a value."""
    values = {"project.root": str(root), "call.mode": mode}
    for prefix, item in (("instance", instance), ("caller", caller)):
        if item is None:
            continue
        values[f"{prefix}.address"] = item.address
        values[f"{prefix}.folder"] = str(item.folder)
        values.update({f"{prefix}.project.{key}": str(item.facts[key]) for key in ("code", "docs")
                       if key in item.facts})
    if instance is not None:
        values["instance.description"] = instance.description
    return values


def resolve_brief(contract: Contract, inputs: Mapping[str, Any] | None, *, system: Mapping[str, str],
                  settings: Mapping[str, Any], required: Sequence[str] = (), label: str = "inputs") -> Brief:
    """Combine and validate the values of a brief.

    ``system`` holds the available system sources, ``settings`` the values of the instance and
    ``required`` the fields a route demands from its caller. Without ``inputs`` the result is a
    preview: nothing is refused and ``missing`` names the required fields still to be supplied.
    """
    passed = dict(inputs or {})
    foreign = sorted(passed.keys() & contract.system.keys())
    if foreign:
        raise KernelError("system_input", f"{label}: FlowKit fills {', '.join(foreign)}; do not pass them.",
                          fields=foreign)
    values: dict[str, Any] = {}
    origins: dict[str, Origin] = {}

    def supply(origin: Origin, supplied: Mapping[str, Any]) -> None:
        for name, value in supplied.items():
            if name not in values:
                values[name], origins[name] = value, origin

    supply("caller", passed)
    supply("system", {name: system[source] for name, source in contract.system.items() if source in system})
    supply("instance", {name: settings[name] for name in contract.settings if name in settings})
    supply("default", contract.settings)

    unmet = [name for name in required if name not in passed]
    if inputs is None:
        absent = [name for name in contract.schema.get("required", ()) if name not in values]
        return Brief(values, origins, tuple(dict.fromkeys((*absent, *unmet))))
    if unmet:
        raise KernelError("schema_validation", f"{label}: this route also requires {', '.join(unmet)}.",
                          label=label, fields=unmet)
    unavailable = {name: source for name, source in contract.system.items()
                   if name in contract.schema["required"] and name not in values}
    if unavailable:
        needs = ", ".join(f"{name} ({source})" for name, source in unavailable.items())
        raise KernelError("missing_system_value", f"{label}: the project has no value for {needs}.",
                          sources=unavailable)
    validate(contract.schema, values, label=label)
    return Brief(values, origins)
