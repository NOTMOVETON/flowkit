"""Public note tools shared by adapters for the project engine."""

from ..files import project_lock
from ..model import EngineError, Project
from ..validation import validate
from .contracts import KNOWLEDGE_TOOLS
from .retrieval import search
from .store import load_note, save_note

__all__ = ["KNOWLEDGE_TOOLS", "knowledge", "knowledge_locked"]


def knowledge(project: Project, session_id: str, operation: str, args: dict) -> dict:
    """Bind notes to their selected project collection, across agent sessions."""
    with project_lock(project.root):
        return knowledge_locked(project, session_id, operation, args)


def knowledge_locked(project: Project, session_id: str, operation: str, args: dict) -> dict:
    """Run in the same project lock as the caller's package and scope selection."""
    if operation not in KNOWLEDGE_TOOLS:
        raise EngineError("unknown_operation", "Unknown knowledge operation.", operation=operation)
    validate(KNOWLEDGE_TOOLS[operation]["inputSchema"], args, label=operation)
    for field in ("depth", "limit", "expected_version"):
        if field in args and type(args[field]) is not int:
            raise EngineError("invalid_value", f"{field} must be an integer.")
    if operation == "search" and not ("query" in args or "semantic_refs" in args):
        raise EngineError("invalid_query", "Supply a query, semantic references, or both.")
    if operation == "notes.save":
        return save_note(project, args)
    if operation == "notes.read":
        return load_note(project, args["instance"], args["ref"])
    return search(project, args)
