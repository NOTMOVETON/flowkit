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


def _operation_lines(extension: Extension) -> list[str]:
    return [f"{key} ({node['handler']}): {node['description']}" + _asks(node)
            for key, node in extension.operations.items()]


def _program_lines(extension: Extension) -> list[str]:
    return [f"{key} ({' '.join(node['run'])}): {node['description']}" + _asks(node)
            for key, node in extension.programs.items()]


def code_lists(extension: Extension) -> dict[str, list[str]]:
    """List everything in an extension that runs on the computer: what it runs and the secrets it asks for."""
    programs = _program_lines(extension)
    return {"operations": _operation_lines(extension),
            **({"programs, which only you start": programs} if programs else {})}


def _asks(node: Mapping[str, Any]) -> str:
    return f" Asks for secrets: {', '.join(node['secrets'])}." if node["secrets"] else ""


def _plain(value: Any) -> str:
    return "".join(char if char.isprintable() else "?" for char in " ".join(str(value).split()))
