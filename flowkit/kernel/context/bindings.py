"""Put the instructions of a skill together in their order of priority."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .document import TextOrigin
from .entry import instance_rule_section, repository_rule_section, rule_entry, user_rule_section, user_rule_title
from .parts import Part, expand
from .routing import ResolvedSkill, Route, instance_skill_rules, user_skill_rules
from .sources import Sources

PRIORITY = ("When these texts disagree, the later one wins: the instructions of the extension, then those of the "
            "calling skill, then the user rules for the extension, then the rules of the instance and of its "
            "repository, then the instructions of the assignment.")


@dataclass(frozen=True)
class Layer:
    """Instructions of one origin, in the order they apply."""

    title: str
    parts: tuple[Part, ...]


def route_additions(target: ResolvedSkill, sources: Sources) -> tuple[Part, ...]:
    """What the callers along the route add to the instructions of the skill they call."""
    where = f"{target.address} route instructions"
    return tuple(part for route in target.routes if "instructions" in route.spec
                 for part in expand(route.caller, [route.spec["instructions"]], sources, where=where))


def route_guidance(route: Route, sources: Sources) -> list[Part]:
    """What a caller itself should know before it uses the route."""
    if "assemble" not in route.spec:
        return []
    return expand(route.caller, [{"assemble": route.spec["assemble"]}], sources, where=f"use {route.alias}")


def instruction_layers(target: ResolvedSkill, sources: Sources, *, additions: Sequence[Part],
                       include_rules: bool = False) -> list[Layer]:
    """Return the instructions of a skill in order of growing priority.

    ``additions`` come from the calling skill. ``include_rules`` includes rules that an entry holds.
    """
    where = f"{target.endpoint} instructions"
    local = instance_skill_rules(target.owner, target.name)
    user = user_skill_rules(target.owner, target.name)
    layers = [Layer(f"From the extension `{target.owner.extension.id}`", tuple(
        expand(target.owner, [target.declaration["instructions"]], sources, where=where,
               replace=local.replace, user_replace=user.replace)))]
    layers.append(Layer("From the calling skill", tuple(additions)))
    user_parts = _user_parts(target, include_rules)
    if user_parts:
        layers.append(Layer(user_rule_title(target.owner), tuple(user_parts)))
    if target.instance is not None:
        layers.append(Layer(f"Rules of the instance `{target.instance.address}`",
                            tuple(_instance_parts(target, sources, include_rules))))
    return [layer for layer in layers if layer.parts]


def _instance_parts(target: ResolvedSkill, sources: Sources, include_rules: bool) -> list[Part]:
    instance = target.instance
    assert instance is not None
    parts: list[Part] = []
    if include_rules and instance.config.rules is not None:
        text = sources.local_text(instance, instance.config.rules, "rules")
        entry = rule_entry(instance, instance_rule_section(instance, text))
        parts.append(Part("rules", text, entry=(entry.slot, entry.section), origin=entry.origin))
    if (source := instance_skill_rules(target.owner, target.name).add) is not None:
        text = sources.local_text(instance, source, f"skills {target.name} add")
        parts.append(Part("add", text, template=True, origin=target.owner.origin))
    if include_rules and (text := sources.repository_rules(instance)):
        entry = rule_entry(instance, repository_rule_section(instance, text))
        parts.append(Part("repository", "##" + entry.section,
                          entry=(entry.slot, entry.section), origin=entry.origin))
    return parts


def _user_parts(target: ResolvedSkill, include_rules: bool) -> list[Part]:
    owner, parts = target.owner, []
    rules = owner.user_rules
    if rules is None:
        return parts
    if include_rules and rules.rules is not None and (section := user_rule_section(owner)) is not None:
        parts.append(Part("user rules", rules.text(rules.rules, "rules"),
                          entry=(section.delivery_slot, section.text), origin=section.origin))
    if (source := user_skill_rules(owner, target.name).add) is not None:
        parts.append(Part("user skill rules", rules.text(source, f"skills {target.name} add"), template=True,
                          origin=TextOrigin(owner.extension.ref)))
    return parts
