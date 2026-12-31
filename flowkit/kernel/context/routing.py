"""Find the skill an address means, following the routes declared with ``use``."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..errors import KernelError
from ..extensions.approvals import Approvals
from ..extensions.contracts import skill_inputs, skill_outputs
from ..extensions.manifest import parse_external
from ..extensions.model import CORE_ID, Extension
from ..extensions.store import ExtensionStore
from ..project.instance import SkillRules
from ..project.tree import Instance, Project, load_pinned
from ..schema import Contract
from .parts import Owner

_MAX_CROSSINGS = 100
_MAX_SEGMENTS = 4096


def skill_rules(owner: Owner, skill: str) -> SkillRules:
    """What the instance changes in one of its skills."""
    return (owner.instance.config.skills.get(skill) if owner.instance else None) or SkillRules()


@dataclass(frozen=True)
class Route:
    """A ``use`` declaration that was followed, and the extension that wrote it."""

    caller: Owner
    alias: str
    spec: dict[str, Any]


@dataclass(frozen=True)
class ResolvedSkill:
    """A skill at the end of an address.

    ``routes`` are the declarations that led across to it; they may add instructions and
    required inputs. ``caller`` is the instance the call comes from, when there is one.
    """

    address: str
    owner: Owner
    name: str
    inputs: Contract
    outputs: Contract
    routes: tuple[Route, ...] = ()
    caller: Instance | None = None

    @property
    def instance(self) -> Instance | None:
        """The instance the skill works in; absent for a one-off call."""
        return self.owner.instance

    @property
    def endpoint(self) -> str:
        """The direct address of the skill, without the route."""
        return f"{self.owner.address}.{self.name}"

    @property
    def declaration(self) -> dict[str, Any]:
        """The skill as the extension declares it."""
        return self.owner.extension.manifest["skills"][self.name]

    @property
    def rules(self) -> SkillRules:
        """What the instance changes in the skill."""
        return skill_rules(self.owner, self.name)

    @property
    def required_inputs(self) -> list[str]:
        """Fields the routes require in addition to the contract."""
        return list(dict.fromkeys(field for route in self.routes for field in route.spec["required_inputs"]))


@dataclass(frozen=True)
class _Step:
    owner: Owner
    name: str
    caller: Instance | None
    routes: tuple[Route, ...] = ()


class Extensions:
    """The extensions a project can call, each loaded once per answer."""

    def __init__(self, project: Project, store: ExtensionStore, approvals: Approvals) -> None:
        self._project = project
        self._store = store
        self._approvals = approvals
        self._loaded: dict[str, Extension] = {CORE_ID: project.core}

    def ids(self) -> list[str]:
        """Ids of extensions declared by the project or installed for the user."""
        installed = {ref.partition("@")[0] for ref in self._store.index()}
        return sorted({*self._project.config.extensions, *installed})

    def load(self, identifier: str) -> Extension:
        """Load the version the project declares, otherwise the newest installed one."""
        if identifier not in self._loaded:
            pin = self._project.config.extensions.get(identifier)
            self._loaded[identifier] = (
                load_pinned(pin, self._project.root, self._store, self._approvals) if pin
                else self._store.load(self._store.latest(identifier)))
        return self._loaded[identifier]


class Router:
    """Resolve skill addresses of one project."""

    def __init__(self, project: Project, extensions: Extensions) -> None:
        self.project = project
        self.extensions = extensions

    def resolve(self, address: str, caller: Instance | None = None) -> ResolvedSkill:
        """Resolve ``<address>.<skill>[.<alias>...]`` or ``ext:<extension>.<skill>[.<alias>...]``.

        ``caller`` is the instance that asks. The extension of the skill must be visible from it.
        """
        step = self._walk(address, caller, ())
        extension, core = step.owner.extension, self.project.core
        found = ResolvedSkill(address, step.owner, step.name, skill_inputs(extension, step.name, core),
                              skill_outputs(extension, step.name, core), step.routes, step.caller)
        known = found.inputs.caller_schema.get("properties", {})
        unknown = [field for field in found.required_inputs if field not in known]
        if unknown:
            raise KernelError("invalid_use", f"{address} requires inputs that {found.endpoint} does not have: "
                              f"{', '.join(unknown)}.", address=address, fields=unknown)
        return found

    def locate(self, address: str, caller: Instance | None) -> tuple[Owner, str]:
        """Split an address into the owner of the skill and the path of names behind it."""
        external = parse_external(address)
        if external is None:
            instance, path = self.project.split(address)
            self._require_visible(caller, instance.extension.id, address)
            return Owner(instance.extension, instance), path
        identifier, path = external
        if caller is None and identifier != CORE_ID:
            raise KernelError("invalid_request", f"Name the instance that calls {address} with from.", address=address)
        self._require_visible(caller, identifier, address)
        return Owner(self.extensions.load(identifier)), path

    def _require_visible(self, caller: Instance | None, extension_id: str, address: str) -> None:
        if caller is not None and not self.project.visible(caller, extension_id):
            raise KernelError("not_visible", f"{address} cannot be used from {caller.address}: its instance file does "
                              f"not make {extension_id} visible.", address=address, caller=caller.address,
                              extension=extension_id)

    def _walk(self, address: str, caller: Instance | None, active: tuple[str, ...]) -> _Step:
        if address in active:
            raise KernelError("route_cycle", f"Routes lead back to {address}.", chain=[*active, address])
        if len(active) >= _MAX_CROSSINGS:
            raise KernelError("route_limit", "Too many routes between instances follow each other.", address=address)
        owner, path = self.locate(address, caller)
        names = path.split(".")
        if len(names) > _MAX_SEGMENTS:
            raise KernelError("route_limit", "The route is too long.", address=address, maximum=_MAX_SEGMENTS)
        step = self._enter(owner, names[0], caller, address)
        for alias in names[1:]:
            step = self._follow(step, alias, address, (*active, address))
        return step

    def _enter(self, owner: Owner, name: str, caller: Instance | None, address: str,
               routes: tuple[Route, ...] = ()) -> _Step:
        skills = owner.extension.manifest["skills"]
        if name not in skills:
            known = [item for item in skills if skill_rules(owner, item).enabled]
            raise KernelError("unknown_skill", f"{owner.address} has no skill {name!r}.", address=address, known=known)
        if not skill_rules(owner, name).enabled:
            raise KernelError("skill_disabled", f"The skill {name} is switched off in {owner.address}.",
                              address=address)
        return _Step(owner, name, caller, routes)

    def _follow(self, step: _Step, alias: str, address: str, active: tuple[str, ...]) -> _Step:
        """Follow one name behind a skill: a route of the extension or one attached by the instance."""
        caller = step.owner.instance or step.caller
        attached = skill_rules(step.owner, step.name).use.get(alias)
        if attached is not None:
            return self._walk(attached, caller, active)
        spec = step.owner.extension.manifest["skills"][step.name]["use"].get(alias)
        if spec is None:
            raise KernelError("unknown_skill", f"{step.owner.address}.{step.name} has no route {alias!r}.",
                              address=address, alias=alias)
        route = Route(step.owner, alias, spec)
        if parse_external(spec["target"]) is None:
            return self._enter(step.owner, spec["target"], caller, address, (route,))
        reached = self._walk(spec["target"], caller, active)
        return _Step(reached.owner, reached.name, reached.caller, (*reached.routes, route))
