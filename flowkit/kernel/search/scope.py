"""Where to search."""

from __future__ import annotations

from ..errors import KernelError
from ..io.paths import contains
from ..project.tree import Instance, Project


def scope_of(project: Project, acting: Instance, *, within: str | None = None, tree: str | None = None,
             whole: bool = False) -> list[Instance]:
    """Return the instances to search in: the acting one, another one, one with all nested in its folder, or all.

    Only instances whose extension is visible from the acting one are returned; one that is asked
    for by name must be visible.
    """
    if (within is not None) + (tree is not None) + whole > 1:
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
        chosen = list(project.instances.values()) if whole else [acting]
    return [item for item in chosen if _visible(project, acting, item)]


def reachable(project: Project, acting: Instance) -> set[str]:
    """Return the addresses that links may lead to from the acting instance: all that are visible from it."""
    return {item.address for item in project.instances.values() if _visible(project, acting, item)}


def _visible(project: Project, acting: Instance, other: Instance) -> bool:
    return other.address == acting.address or project.visible(acting, other.extension.id)
