"""Put the instructions of a skill together: extension, instance, route and assignment."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from ..errors import KernelError
from .parts import Part, expand
from .routing import ResolvedSkill, Route
from .sources import Sources

PRIORITY = ("When these texts disagree, the later one wins: the instructions of the extension, then the rules of "
            "the instance and of its repository, then the instructions of the assignment.")


@dataclass(frozen=True)
class Layer:
    """Instructions of one origin, in the order they apply."""

    title: str
    parts: tuple[Part, ...]


def route_additions(target: ResolvedSkill, sources: Sources) -> tuple[Part, ...]:
    """What the callers along the route add to the instructions of the skill they call."""
    where = f"{target.address} route instructions"
    return tuple(part for route in target.routes if "instructions" in route.spec
                 for part in _public(expand(route.caller, [route.spec["instructions"]], sources, where=where), where))


def route_guidance(route: Route, sources: Sources) -> list[Part]:
    """What a caller itself should know before it uses the route."""
    if "assemble" not in route.spec:
        return []
    where = f"use {route.alias}"
    return _public(expand(route.caller, [{"assemble": route.spec["assemble"]}], sources, where=where), where)


def _public(parts: list[Part], where: str) -> list[Part]:
    """Refuse state in texts that cross from one skill to another: the state is private."""
    if any(part.state_fields for part in parts):
        raise KernelError("invalid_assembly", f"State fields cannot appear in {where}.", field=where)
    return parts


def instruction_layers(target: ResolvedSkill, sources: Sources, *, additions: Sequence[Part],
                       include_rules: bool = False, assignment: str | None = None) -> list[Layer]:
    """Return the instructions of a skill in order of growing priority.

    ``additions`` come from the calling skill. ``include_rules`` repeats the rules an instance
    has for every skill, for a reader that does not receive the instance entry.
    """
    where = f"{target.endpoint} instructions"
    layers = [Layer(f"From the extension `{target.owner.extension.id}`", tuple(
        expand(target.owner, [target.declaration["instructions"]], sources, where=where,
               replace=target.rules.replace)))]
    layers.append(Layer("From the calling skill", tuple(additions)))
    if target.instance is not None:
        own = []
        if include_rules and target.instance.config.rules is not None:
            own.append(Part("rules", sources.local_text(target.instance, target.instance.config.rules, "rules"),
                            shared=True))
        if target.rules.add is not None:
            text = sources.local_text(target.instance, target.rules.add, f"skills {target.name} add")
            own.append(Part("add", text, template=True))
        layers.append(Layer(f"Rules of the instance `{target.instance.address}`", tuple(own)))
    if assignment:
        layers.append(Layer("From the assignment", (Part("assignment", assignment),)))
    return [layer for layer in layers if layer.parts]
