"""Where to search."""

from __future__ import annotations

from dataclasses import dataclass

from ..errors import KernelError
from ..io.paths import contains, relative_path
from ..project.tree import Instance, Project
from .api import Request


@dataclass(frozen=True)
class Scope:
    """Where direct hits may lie: addresses of instances, types and folders; of the latter two empty means any."""

    addresses: frozenset[str]
    types: frozenset[str]
    folders: frozenset[str]


def scope_of(project: Project, request: Request) -> Scope:
    """Check what a request is limited to and normalize it."""
    return Scope(frozenset(instance.address for instance in _instances(project, request)),
                 frozenset(name.rpartition(".")[2] for name in request.types),
                 frozenset(relative_path(folder, "folder") for folder in request.folders))


def _instances(project: Project, request: Request) -> list[Instance]:
    """Return the instances to search in: the acting one, another one, one with all nested in its folder, or all.
    Without an acting one these are all unless one is chosen.

    Only instances whose extension is visible from the acting one are returned; one that is asked
    for by name must be visible.
    """
    acting, within, tree = request.acting, request.within, request.tree
    if (within is not None) + (tree is not None) + request.whole > 1:
        raise KernelError("invalid_request", "Choose one of in, tree and project.")
    if within is not None:
        chosen = [project.instance(within)]
        if not _visible(project, acting, chosen[0]):
            extension = chosen[0].extension.id
            raise KernelError("not_visible", f"The extension {extension} of {within} is not visible from "
                              f"{acting.address}.", address=within, extension=extension, acting=acting.address)
        return chosen
    if tree is not None:
        folder = project.path_of(tree)
        chosen = [item for item in project.instances.values() if contains(folder, item.path)]
    else:
        chosen = list(project.instances.values()) if request.whole or acting is None else [acting]
    return [item for item in chosen if _visible(project, acting, item)]


def reachable(project: Project, acting: Instance | None) -> set[str]:
    """Return the addresses that links may lead to from the acting instance: all that are visible from it."""
    return {item.address for item in project.instances.values() if _visible(project, acting, item)}


def _visible(project: Project, acting: Instance | None, other: Instance) -> bool:
    return acting is None or other.address == acting.address or project.visible(acting, other.extension.id)
