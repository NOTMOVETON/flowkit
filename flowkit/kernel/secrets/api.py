"""The public side of secrets: which needs instances have, what a person granted, and handing them over.

A person puts secrets into a store, an extension declares what it needs, an instance names the secret for each
need, and a person allows it. Only then the code of an operation gets it. Everything else in FlowKit, and every
agent, sees names and whether they are set. Other areas use ``kernel.secrets``, a :class:`Secrets`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
import shlex
from typing import Any, Iterable, Mapping

from ..errors import KernelError
from ..extensions.approvals import Approvals, code_origin
from ..extensions.manifest import secret_variable
from ..extensions.model import Extension
from ..project.tree import Instance
from .masking import Mask, texts_in
from .stores import PLACES, Place, SecretFile, Stores, set_command

__all__ = ["PLACES", "Delivery", "Mask", "Need", "Place", "SecretFile", "Secrets", "bound_name", "set_command",
           "texts_in"]

# An answer of an operation cannot hold more, so a larger file is not looked for in it.
_MAX_HIDDEN_BYTES = 1024 * 1024


def bound_name(instance: Instance, need: str) -> str:
    """Return the name of the secret an instance uses for a need: by default that of the need."""
    return instance.config.secrets.get(need, need)


def _users_of(code: Mapping[str, Mapping[str, Any]], need: str) -> list[str]:
    """Return which of the operations or programs of an extension get the secret for a need."""
    return sorted(key for key, node in code.items() if need in node["secrets"])


@dataclass(frozen=True)
class Need:
    """A need of the extension of an instance and how it is met on this machine.

    ``secret`` is the name the instance uses and ``bound`` tells whether ``instance.yaml`` gives it. ``file`` is
    absent when no store has it, and ``unusable`` says why it cannot be handed over or a store could not be asked.
    ``agreed`` holds the terms a person agreed to at any time, ``terms`` those of now.
    """

    instance: Instance
    name: str
    secret: str
    file: SecretFile | None
    unusable: KernelError | None
    agreed: Mapping[str, Any] | None

    @property
    def declared(self) -> Mapping[str, Any]:
        """What the extension says about the need: ``description``, ``as`` and ``required``."""
        return self.instance.extension.manifest["secrets"][self.name]

    @property
    def bound(self) -> bool:
        """Whether the instance names the secret itself."""
        return self.name in self.instance.config.secrets

    @property
    def operations(self) -> list[str]:
        """The operations that get the secret."""
        return _users_of(self.instance.extension.operations, self.name)

    @property
    def programs(self) -> list[str]:
        """The programs that get the secret."""
        return _users_of(self.instance.extension.programs, self.name)

    @property
    def users(self) -> dict[str, list[str]]:
        """All code that gets the secret. ``programs`` is there only when there are any."""
        return {"operations": self.operations, **({"programs": self.programs} if self.programs else {})}

    @cached_property
    def terms(self) -> dict[str, Any] | None:
        """What a person agrees to when they allow the need now; nothing as long as the secret is missing.

        The store belongs to it, so that a secret of the user never takes the place of one of the project unnoticed.
        """
        if self.file is None:
            return None
        return {"secret": self.secret, "store": self.file.place, **code_origin(self.instance.extension),
                **self.users}

    @property
    def granted(self) -> bool:
        """Whether the code may have the secret: a person agreed to exactly the terms of now."""
        return self.terms is not None and self.terms == self.agreed

    @property
    def status(self) -> str:
        """``ready``, ``unbound``, ``missing``, ``invalid`` or ``not_granted``."""
        if self.unusable is not None:
            return "invalid"
        if self.file is None:
            return "missing" if self.bound else "unbound"
        return "ready" if self.granted else "not_granted"

    @property
    def wanted(self) -> bool:
        """Whether somebody misses the secret: the code requires it, or the owner has begun to set it up."""
        return self.declared["required"] or self.bound or self.file is not None or self.unusable is not None

    @property
    def command(self) -> str | None:
        """What a person runs to make the secret available, if a command can do it."""
        if self.unusable is not None:
            return self.unusable.details.get("command")
        allow = f"flowkit allow-secret {shlex.quote(self.instance.address)} {self.name}"
        both = f"{set_command(self.secret)} && {allow}"
        return {"unbound": both, "missing": both, "not_granted": allow}.get(self.status)

    def file_to_grant(self) -> SecretFile:
        """Return the usable secret file before asking for or recording a person's agreement."""
        if self.file is not None and self.unusable is None:
            return self.file
        problem = self.problem()
        assert problem is not None
        raise problem

    def problem(self) -> KernelError | None:
        """Say why the code cannot have the secret and what a person does about it."""
        address, details = self.instance.address, {"instance": self.instance.address, "need": self.name,
                                                   "secret": self.secret, "command": self.command}
        if self.unusable is not None:
            return self.unusable
        if self.file is None:
            other = "" if self.bound else (" If it is stored under another name, write that name under secrets in "
                                           "instance.yaml.")
            return KernelError("secret_missing", f"{address} needs the secret {self.secret} for {self.name}, and no "
                               f"store has it. A person can store and allow it in a terminal with: "
                               f"{self.command}{other}", **details)
        if self.granted:
            return None
        ended = (" What was allowed before had another name, store, extension or list of operations and programs."
                 if self.agreed is not None else "")
        return KernelError("secret_not_granted", f"A person has not allowed {address} to use the secret {self.secret} "
                           f"for {self.name}.{ended} They can do it in a terminal with: {self.command}", **details)


@dataclass(frozen=True)
class Delivery:
    """What the process of an operation or a program gets, and what takes it out of an answer again."""

    environment: Mapping[str, str] = field(default_factory=dict)
    mask: Mask = field(default_factory=Mask)


class Secrets:
    """The secrets of one project and its user."""

    def __init__(self, project: Path | None, user: Path, approvals: Approvals) -> None:
        self._project = project
        self._approvals = approvals
        self.stores = Stores(project, user)

    @property
    def _root(self) -> Path:
        assert self._project is not None  # Instances exist only in a project.
        return self._project

    def need(self, instance: Instance, name: str, *, verify_value: bool = True) -> Need:
        """Find out how one need is met. Skip reading the value when only setup is checked."""
        declared = instance.extension.manifest["secrets"]
        if name not in declared:
            raise KernelError("unknown_secret", f"{instance.extension.id} declares no secret {name!r}.", need=name,
                              instance=instance.address, known=sorted(declared))
        secret, file, unusable = bound_name(instance, name), None, None
        try:
            file = self.stores.find(secret)
            if verify_value and file is not None and declared[name]["as"] == "value":
                file.value()
        except KernelError as exc:
            unusable = exc
        return Need(instance, name, secret, file, unusable,
                    self._approvals.secret_terms(self._root, instance.path, name))

    def needs(self, instance: Instance, *, verify_value: bool = True) -> list[Need]:
        """Return all needs of an instance."""
        return [self.need(instance, name, verify_value=verify_value) for name in instance.extension.manifest["secrets"]]

    def unbound(self, instances: Iterable[Instance], place: Place) -> list[str]:
        """List the names in a store that none of the instances uses."""
        used = {bound_name(instance, name) for instance in instances for name in instance.extension.manifest["secrets"]}
        return [name for name in self.stores.names(place) if name not in used]

    def allow(self, need: Need, instance: Instance) -> None:
        """Record the terms shown to a person if the secret can still be handed over on those terms."""
        current = self.need(instance, need.name)
        current.file_to_grant()
        if current.terms != need.terms or instance.path != need.instance.path:
            command = f"flowkit allow-secret {shlex.quote(need.instance.address)} {need.name}"
            raise KernelError("secret_not_granted", "The terms changed while the question was open. "
                              f"To see the new terms, run: {command}", command=command)
        assert need.terms is not None
        self._approvals.allow_secret(self._root, need.instance.path, need.name, need.terms)

    def revoke(self, instance: str, need: str) -> bool:
        """Take back what was allowed for a need of the instance in a folder, also when it is broken."""
        return self._approvals.revoke_secret(self._root, instance, need)

    def deliver(self, extension: Extension, instance: Instance | None, operation: str) -> Delivery:
        """Prepare what an operation gets. A required secret that it cannot have stops the call."""
        return self._deliver(extension, instance, "operation", operation, extension.operations[operation]["secrets"])

    def deliver_to_program(self, instance: Instance, program: str) -> Delivery:
        """Prepare what a program of an instance gets, by the same rules as for an operation."""
        extension = instance.extension
        return self._deliver(extension, instance, "program", program, extension.programs[program]["secrets"])

    def _deliver(self, extension: Extension, instance: Instance | None, kind: str, user: str,
                 names: list[str]) -> Delivery:
        required = [name for name in names if extension.manifest["secrets"][name]["required"]]
        if instance is None:
            if required:
                raise KernelError("secret_not_granted", f"{user} needs the secret {', '.join(required)}, which "
                                  f"only an instance can have. Connect one of {extension.id} and call the "
                                  "operation there.",
                                  extension=extension.ref, needs=required, **{kind: user})
            return Delivery()
        environment, hidden, problems = {}, [], []
        for need in (self.need(instance, name) for name in names):
            try:
                if (problem := need.problem()) is not None:
                    raise problem
                assert need.file is not None
                form = need.declared["as"]
                given = need.file.value() if form == "value" else str(need.file.path)
                hidden.append(given if form == "value" else _shown_text(need.file))
                environment[secret_variable(need.name, form)] = given
            except KernelError as exc:
                if need.name in required:
                    problems.append(exc)
        if problems:
            first, *others = problems
            raise first if not others else KernelError(
                first.code, " ".join(problem.message for problem in problems),
                problems=[problem.as_dict() for problem in problems], **{kind: user})
        return Delivery(environment, Mask(hidden))

    def diagnostic_mask(self, extra: Iterable[str] = ()) -> Mask:
        """Build the same mask used on process output, for explicitly requested private copies.

        The caller gets a filter, never the secret texts. Look in both stores even when a project name
        shadows a user name. Do not silently write an unfiltered copy when a store cannot be read.
        """
        values = list(extra)
        for place in PLACES:
            for name in self.stores.names(place):
                secret = self.stores.find(name, (place,))
                if secret is not None:
                    try:
                        values.append(secret.content(_MAX_HIDDEN_BYTES).decode("utf-8").strip())
                    except UnicodeError:
                        continue
                    except KernelError as exc:
                        if exc.code != "file_too_large":
                            raise
        return Mask(values)

    def value(self, name: str) -> str | None:
        """Return a secret that a setting of the user names, or ``None`` when no store has it.

        The user comes first here: a project must not put another account in the place of theirs.
        """
        found = self.stores.find(name, ("user", "project"))
        return found.value() if found is not None else None


def _shown_text(file: SecretFile) -> str:
    """Return the content of a file that is handed over by its path, as far as it could be printed as text."""
    try:
        return file.content(_MAX_HIDDEN_BYTES).decode("utf-8").strip()
    except (KernelError, UnicodeError):
        return ""
