"""Show a person exactly what a command is about to allow or change, before it does so."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Iterable, Mapping

from ..extensions.model import Extension

if TYPE_CHECKING:
    from ..api import Kernel


def ask(kernel: Kernel, action: str, facts: Mapping[str, Any], listed: Mapping[str, Iterable[str]] | None = None,
        ) -> None:
    """Show an action with its facts and lists and go on only if the person agrees.

    The texts come from projects and extensions, so nothing in them may control the terminal.
    """
    lines = [f"{action}:"]
    lines += [f"  {name}: {_plain(value)}" for name, value in facts.items() if value is not None]
    for name, items in (listed or {}).items():
        shown = [f"    {_plain(item)}" for item in items]
        lines += [f"  {name}:", *(shown or ["    none"])]
    kernel.confirm("\n".join(lines))


def extension_facts(extension: Extension, source: str | None = None) -> dict[str, Any]:
    """Return what identifies the files of an extension."""
    facts = {"extension": extension.ref, "description": extension.description, "source": source}
    return {**facts, **({"folder": extension.root} if extension.origin == "working" else {"digest": extension.digest})}


def operation_lines(extension: Extension) -> list[str]:
    """Describe the operations of an extension with the files they run and the secrets they ask for."""
    return [f"{key} ({node['handler']}): {node['description']}"
            + (f" Asks for secrets: {', '.join(node['secrets'])}." if node["secrets"] else "")
            for key, node in extension.operations.items()]


def _plain(value: Any) -> str:
    return "".join(char if char.isprintable() else "?" for char in " ".join(str(value).split()))
