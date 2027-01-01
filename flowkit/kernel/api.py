"""The boundary of the kernel: one table of commands and one way to run them."""

from __future__ import annotations

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from functools import cached_property
import os
from pathlib import Path
import time
from types import MappingProxyType
from typing import Any, Callable, ContextManager, Iterable, Iterator, Mapping

from .commands import (
    config, context, extensions, feedback, following, hooks, programs, project, search, secrets, state, storage, work,
)
from .commands.base import Command, command_line
from .config import UserConfig, merge_search
from .context.entry import default_providers
from .context.fitting import text_size
from .context.providers import OpenObserver
from .errors import KernelError
from .extensions.approvals import Approvals
from .extensions.checks import load_extension
from .extensions.model import CORE_ID, Extension
from .extensions.sources import Sources, default_sources
from .extensions.state_parts import Forms
from .extensions.store import ExtensionStore
from .io.kept import Kept
from .io.paths import PROJECT_FILE, UserPaths, discover
from .io.store import Store
from .io.yaml import dump, load_value
from .programs.services import ServiceManager
from .programs.systemd import SystemdUser
from .project.config import load_config
from .project.tree import Instance, Project, load_project
from .schema import json_text, validate
from .search.api import SearchContext, SearchFactory, SearchService
from .search.defaults import default_parts
from .search.service import Search
from .secrets.api import Secrets
from .state.api import Kind, StateFactory, StateService
from .state.kinds import KINDS
from .state.service import State
from .storage.api import Observer, ReferenceSource, RenameObserver, Rewriter, StorageFactory, StorageService
from .storage.service import Storage

__all__ = ["BUNDLED", "COMMANDS", "Command", "Kept", "Kernel", "KernelError", "Services", "Setup", "UserPaths",
           "discover", "dispatch", "dump", "load_value", "text_size"]

BUNDLED = Path(__file__).resolve().parents[1] / "extensions"
AREAS = (project, extensions, context, storage, state, work, search, following, hooks, config, secrets, programs, feedback)
COMMANDS: tuple[Command, ...] = tuple(command for area in AREAS for command in area.COMMANDS)


def _by_name(commands: Iterable[Command]) -> Mapping[str, Command]:
    table: dict[str, Command] = {}
    for command in commands:
        if command.name in table:
            raise ValueError(f"Two commands are named {command.name}.")
        table[command.name] = command
    return MappingProxyType(table)


_TABLE = _by_name(COMMANDS)


@dataclass
class Services:
    """The areas that are replaced as a whole: each field holds what opens the service of one.

    Every kernel has an object of its own, and a ``setup`` function may put something else here.
    """

    storage: StorageFactory
    state: StateFactory
    search: SearchFactory


def default_services() -> Services:
    """The implementations FlowKit comes with. Nothing else in the kernel names them."""
    return Services(storage=Storage, state=State, search=Search)


Setup = Callable[["Kernel"], None]
# Hears the name, arguments, error code (None for success) and elapsed milliseconds after a command.
CommandObserver = Callable[["Kernel", Command, Mapping[str, Any], "str | None", int], None]
# Sees the state of an instance right before and after a change of it.
StateGuard = Callable[[StateService, Instance], ContextManager[None]]
# Hears that an instance lies in another folder, given with the former and the new one. What an area keeps by
# folder moves along.
FolderObserver = Callable[[str, str], None]
# Told how many of all parts a long command has done and, if known, how many seconds are left.
Progress = Callable[[int, int, "float | None"], None]


class Kernel:
    """Everything one command needs, built from a project root and the folders of a user.

    ``setup`` is called last with the new kernel. It may replace or add parts, just as the
    ``setup`` function of a commands module does.
    """

    def __init__(self, root: Path | None, user: UserPaths, *, bundled: Path = BUNDLED,
                 sources: Sources | None = None, cancelled: Callable[[], bool] | None = None,
                 confirm: Callable[[str], bool] | None = None, enter: Callable[[str], str] | None = None,
                 progress: Progress | None = None, kept: Kept | None = None, setup: Setup | None = None,
                 session: str | None = None, session_info: Mapping[str, str] | None = None) -> None:
        self._root = root
        self.user = user
        self.bundled = bundled
        self.sources = sources or default_sources(bundled)
        self._cancelled = cancelled
        self._confirm = confirm
        self._enter = enter
        self._progress = progress
        # What the process keeps between commands. Without an owner nothing outlives this one.
        self.kept = kept or Kept()
        # The session whose work the changes of this command are; nobody's when it only notices an edit.
        self.author = session
        self.session_info = session_info or {}
        self.approvals = Approvals(user.approvals, (user.config, user.data, user.cache))
        self.config = UserConfig(user.config_file)
        # Extension points. An area joins in from the optional ``setup(kernel)`` function of its
        # commands module, so adding or replacing an area never means editing another one.
        self.services = default_services()
        self.providers = default_providers()
        self.command_observers: list[CommandObserver] = []
        self.change_observers: list[Observer] = []
        self.rename_observers: list[RenameObserver] = []
        self.folder_observers: list[FolderObserver] = []
        self.reference_sources: list[ReferenceSource] = []
        self.reference_rewriters: list[Rewriter] = []
        self.open_observers: list[OpenObserver] = []
        self.state_guards: list[StateGuard] = []
        self.state_kinds: dict[str, Kind] = dict(KINDS)
        self.search_parts = default_parts()
        self.service_managers: list[ServiceManager] = [SystemdUser(os.environ)]
        for join in (*(getattr(area, "setup", None) for area in AREAS), setup):
            if join is not None:
                join(self)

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

    @contextmanager
    def unattributed(self) -> Iterator[None]:
        """Take changes that are found now for the work of somebody else, not of the session."""
        author, self.author = self.author, None
        try:
            yield
        finally:
            self.author = author

    @contextmanager
    def changing_state(self, state: StateService, instance: Instance) -> Iterator[None]:
        """Surround a change of the state of an instance, inside the project lock, for those who follow it."""
        with ExitStack() as held:
            for guard in self.state_guards:
                held.enter_context(guard(state, instance))
            yield

    def stop_if_cancelled(self) -> None:
        """End a command whose caller will not hear its answer, before anything is noted as told to them."""
        if self._cancelled is not None and self._cancelled():
            raise KernelError("cancelled", "The call was cancelled. What it would have told comes with the next one.")

    def progress(self, done: int, total: int, seconds: float | None) -> None:
        """Tell the caller how far a long command is, and stop it if nobody waits for it any more."""
        self.stop_if_cancelled()
        if self._progress is not None:
            self._progress(done, total, seconds)

    def confirm(self, text: str) -> None:
        """Show a person what is about to happen and stop unless they agree."""
        if self._confirm is not None and not self._confirm(text):
            raise KernelError("not_confirmed", "Not confirmed. Nothing was changed.")

    def enter(self, prompt: str) -> str:
        """Let a person type something that must not be seen."""
        if self._enter is None:
            raise KernelError("human_required", "Only a person in an interactive terminal can type a value that is not "
                              "shown. A file can be given instead with --from-file.")
        return self._enter(prompt)

    @cached_property
    def core(self) -> Extension:
        """The bundled Core."""
        return load_extension(self.bundled / CORE_ID, "bundled", forms=self._part_forms())

    @cached_property
    def store(self) -> ExtensionStore:
        """Extensions installed for the user."""
        return ExtensionStore(self.user.extensions, self.core, self.bundled, self._part_forms())

    def _part_forms(self) -> Forms:
        """What extensions may declare for the kinds of state parts that are registered."""
        return {name: kind.form for name, kind in self.state_kinds.items()}

    @cached_property
    def database(self) -> Store:
        """The machine-local database of the project: what sessions, assignments and notices need."""
        return Store(self.root)

    def project(self) -> Project:
        """Load the project as it is on disk now."""
        return load_project(self.root, self.store, self.approvals)

    def open_storage(self, project: Project | None = None, *, without: Observer | None = None) -> StorageService:
        """Open the notes of a project, by default of this one as it is on disk now.

        ``without`` is an observer that must not hear of the changes made here.
        """
        return self.services.storage(
            project or self.project(), observers=[item for item in self.change_observers if item is not without],
            rename_observers=self.rename_observers, reference_sources=self.reference_sources,
            reference_rewriters=self.reference_rewriters, kept=self.kept)

    def open_state(self, storage: StorageService) -> StateService:
        """Open the state of the project whose notes these are."""
        return self.services.state(storage, kinds=self.state_kinds, store=Store(storage.root))

    @cached_property
    def secrets(self) -> Secrets:
        """The secrets of the project and of the user."""
        return Secrets(self._root, self.user.secrets, self.approvals)

    @cached_property
    def search(self) -> SearchService:
        """The search of the project."""
        return self.services.search(self.root, self.search_context)

    def search_context(self) -> SearchContext:
        """What search is built from now; outside a project only the settings of the user count."""
        project = load_config(self.root).search if self.has_project else {}
        settings = merge_search(self.config.load().get("search", {}), project)
        return SearchContext(settings, self.search_parts, self.user.models, os.environ, self.secrets.value, self.kept,
                             self.progress)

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


def _needs_a_person(command: Command, args: Mapping[str, Any]) -> KernelError:
    return KernelError("human_required", f"Only a person can run {command.name}, in an interactive terminal: "
                       f"{command_line(command, args)}", command=command.name)


def dispatch(command: str, args: dict[str, Any], *, session: str | None = None, human: bool = False,
             session_info: Mapping[str, str] | None = None,
             root: Path | None = None, cancelled: Callable[[], bool] | None = None,
             confirm: Callable[[str], bool] | None = None, enter: Callable[[str], str] | None = None,
             progress: Progress | None = None, kept: Kept | None = None, setup: Setup | None = None) -> dict[str, Any]:
    """Run a command and return ``{ok: true, ...}`` or ``{ok: false, error: ...}``.

    Without ``root`` the project is looked for from the current folder upwards. ``human`` may be
    true only when a person runs the command in an interactive terminal; ``confirm`` then shows them a
    text that says exactly what will be allowed or changed, and returns whether they agree. Without it
    the caller has taken care of that. ``enter`` shows them a prompt and returns what they type without
    showing it. ``cancelled`` tells whether the caller has given the call up; commands that take long, wait or tell
    something only once ask it. ``progress`` hears how far a long command is. A process that runs many commands owns
    one :class:`Kept` and passes it as ``kept`` every time, so that a loaded model serves all of them.
    ``session_info`` is session metadata supplied by the wrapper, separate from command arguments.
    ``setup`` may replace or add parts of the kernel before the command runs.
    """
    started = time.monotonic()
    kernel = None
    try:
        spec = _TABLE.get(command)
        if spec is None:
            raise KernelError("unknown_command", f"Unknown command {command!r}.", known=sorted(_TABLE))
        refused = spec.audience == "human" and not human
        if refused and spec.standing is None:
            raise _needs_a_person(spec, args)
        try:
            validate(spec.arguments, args, label=command)
            kernel = Kernel(_project_root(spec, root), UserPaths.from_environment(), cancelled=cancelled,
                            confirm=confirm, enter=enter, progress=progress, kept=kept, setup=setup,
                            session=session, session_info=session_info)
            allowed = not refused or (spec.standing is not None and spec.standing(kernel, args))
        except KernelError as exc:
            if refused:
                raise _needs_a_person(spec, args) from exc
            raise
        if not allowed:
            raise _needs_a_person(spec, args)
        result = {"ok": True, **spec.run(kernel, session, args)}
        json_text(result)
    except KernelError as exc:
        result = {"ok": False, "error": exc.as_dict()}
    except OSError as exc:
        result = {"ok": False, "error": KernelError(
            "file_error", f"A file could not be accessed: {exc.strerror}.", path=str(exc.filename or "")).as_dict()}
    if kernel is not None and spec is not None:
        duration_ms = round((time.monotonic() - started) * 1000)
        code = None if result["ok"] else result["error"]["code"]
        for observer in kernel.command_observers:
            observer(kernel, spec, args, code, duration_ms)
    return result
