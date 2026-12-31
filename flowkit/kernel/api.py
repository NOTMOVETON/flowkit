"""The boundary of the kernel: one table of commands and one way to run them."""

from __future__ import annotations

from functools import cached_property
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Iterable, Mapping

from .commands import config, context, extensions, hooks, project, search, state, storage, work
from .commands.base import Command
from .config import UserConfig
from .context.entry import default_providers
from .context.fitting import text_size
from .context.providers import OpenObserver
from .errors import KernelError
from .extensions.approvals import Approvals
from .extensions.checks import load_extension
from .extensions.model import CORE_ID, Extension
from .extensions.sources import Sources, default_sources
from .extensions.store import ExtensionStore
from .io.paths import PROJECT_FILE, UserPaths, discover
from .io.yaml import dump, load_value
from .project.tree import Project, load_project
from .schema import json_text, validate
from .search.defaults import default_parts
from .sessions.store import Store
from .storage.relink import Rewriter

__all__ = ["BUNDLED", "COMMANDS", "Command", "Kernel", "KernelError", "UserPaths", "discover", "dispatch", "dump",
           "load_value", "text_size"]

BUNDLED = Path(__file__).resolve().parents[1] / "extensions"
AREAS = (project, extensions, context, storage, state, work, search, hooks, config)
COMMANDS: tuple[Command, ...] = tuple(command for area in AREAS for command in area.COMMANDS)


def _by_name(commands: Iterable[Command]) -> Mapping[str, Command]:
    table: dict[str, Command] = {}
    for command in commands:
        if command.name in table:
            raise ValueError(f"Two commands are named {command.name}.")
        table[command.name] = command
    return MappingProxyType(table)


_TABLE = _by_name(COMMANDS)


class Kernel:
    """Everything one command needs, built from a project root and the folders of a user."""

    def __init__(self, root: Path | None, user: UserPaths, *, bundled: Path = BUNDLED,
                 sources: Sources | None = None, cancelled: Callable[[], bool] | None = None,
                 confirm: Callable[[str], bool] | None = None) -> None:
        self._root = root
        self.user = user
        self.bundled = bundled
        self.sources = sources or default_sources(bundled)
        self._cancelled = cancelled
        self._confirm = confirm
        self.approvals = Approvals(user.approvals, (user.config, user.data, user.cache))
        self.config = UserConfig(user.config_file)
        # Extension points. An area joins in from the optional ``setup(kernel)`` function of its
        # commands module, so adding or replacing an area never means editing another one.
        self.providers = default_providers()
        self.change_observers: list[Any] = []
        self.reference_sources: list[Any] = []
        self.reference_rewriters: list[Rewriter] = []
        self.open_observers: list[OpenObserver] = []
        self.search_parts = default_parts()
        for area in AREAS:
            setup = getattr(area, "setup", None)
            if setup is not None:
                setup(self)

    @property
    def has_project(self) -> bool:
        """Tell whether the command runs in a project."""
        return self._root is not None

    @property
    def root(self) -> Path:
        """The project root."""
        if self._root is None:
            raise KernelError("project_not_found", "No FlowKit project here. Choose its root or run flowkit init.")
        return self._root

    def stop_if_cancelled(self) -> None:
        """End a command whose caller will not hear its answer, before anything is noted as told to them."""
        if self._cancelled is not None and self._cancelled():
            raise KernelError("cancelled", "The call was cancelled. What it would have told comes with the next one.")

    def confirm(self, text: str) -> None:
        """Show a person what is about to happen and stop unless they agree."""
        if self._confirm is not None and not self._confirm(text):
            raise KernelError("not_confirmed", "Not confirmed. Nothing was changed.")

    @cached_property
    def core(self) -> Extension:
        """The bundled Core."""
        return load_extension(self.bundled / CORE_ID, "bundled")

    @cached_property
    def store(self) -> ExtensionStore:
        """Extensions installed for the user."""
        return ExtensionStore(self.user.extensions, self.core, self.bundled)

    @cached_property
    def database(self) -> Store:
        """The machine-local database of the project: what sessions, assignments and notices need."""
        return Store(self.root)

    def project(self) -> Project:
        """Load the project as it is on disk now."""
        return load_project(self.root, self.store, self.approvals)

    def require_approved(self) -> None:
        """Refuse to give project content to an agent before a person approved the project."""
        if not self.approvals.project_allowed(self.root):
            raise KernelError("project_not_approved", "A person must review this project and run: flowkit allow",
                              root=str(self.root))


def _project_root(command: Command, root: Path | None) -> Path | None:
    if command.project == "new":
        return Path(root or Path.cwd()).resolve()
    if root is None:
        found = discover(Path.cwd())
    else:
        try:
            chosen = Path(root).resolve(strict=True)
        except (OSError, RuntimeError, ValueError) as exc:
            raise KernelError("invalid_path", "Cannot open the project folder.", path=str(root)) from exc
        found = chosen if discover(chosen) == chosen else None
    if found is None and command.project == "required":
        raise KernelError("project_not_found", f"No {PROJECT_FILE} here. Choose the project root or run flowkit init.",
                          path=str(root or Path.cwd()))
    return found


def dispatch(command: str, args: dict[str, Any], *, session: str | None = None, human: bool = False,
             root: Path | None = None, cancelled: Callable[[], bool] | None = None,
             confirm: Callable[[str], bool] | None = None) -> dict[str, Any]:
    """Run a command and return ``{ok: true, ...}`` or ``{ok: false, error: ...}``.

    Without ``root`` the project is looked for from the current folder upwards. ``human`` may be
    true only when a person runs the command in an interactive terminal; ``confirm`` then shows them a
    text that says exactly what will be allowed or changed, and returns whether they agree. Without it
    the caller has taken care of that. ``cancelled`` tells whether
    the caller has given the call up; commands that wait or tell something only once ask it.
    """
    try:
        spec = _TABLE.get(command)
        if spec is None:
            raise KernelError("unknown_command", f"Unknown command {command!r}.", known=sorted(_TABLE))
        if spec.audience == "human" and not human:
            raise KernelError("human_required", f"Only a person can run {command}, in an interactive terminal.",
                              command=command)
        validate(spec.arguments, args, label=command)
        kernel = Kernel(_project_root(spec, root), UserPaths.from_environment(), cancelled=cancelled,
                        confirm=confirm)
        result = {"ok": True, **spec.run(kernel, session, args)}
        json_text(result)
        return result
    except KernelError as exc:
        return {"ok": False, "error": exc.as_dict()}
    except OSError as exc:
        return {"ok": False, "error": KernelError(
            "file_error", f"A file could not be accessed: {exc.strerror}.", path=str(exc.filename or "")).as_dict()}
