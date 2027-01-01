"""List and run programs of extensions."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Iterator

from ..context.providers import Scope, Section
from ..errors import KernelError
from ..extensions.programs import effective_settings, program_url
from ..programs.launch import program_environment, run_program
from ..programs.runs import Runs
from ..project.tree import Instance, Project
from .base import Command, arguments, command_line, text
from .storage import ATTENTION_ORDER

if TYPE_CHECKING:
    from ..api import Kernel

PROGRAMS_ORDER = ATTENTION_ORDER + 20


def setup(kernel: Kernel) -> None:
    """Join the kernel: the entry of an instance says that there are programs."""
    kernel.providers.register("programs", _section, order=PROGRAMS_ORDER)


def _section(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    if scope.kind == "instance" and scope.instance is not None and scope.instance.extension.programs:
        names = ", ".join(f"`{name}`" for name in scope.instance.extension.programs)
        yield Section("list", f"Programs: {names}. See `programs {scope.instance.address}`.")


def _known(instance: Instance, program: str) -> None:
    if program not in instance.extension.programs:
        raise KernelError("unknown_program", f"{instance.extension.id} has no program {program!r}.", program=program,
                          instance=instance.address, known=sorted(instance.extension.programs))


def _start_line(instance: str, program: str) -> str:
    return command_line(_RUN, {"instance": instance, "program": program})


def _describe(kernel: Kernel, project: Project, instance: Instance, program: str) -> dict[str, Any]:
    extension = instance.extension
    url = program_url(extension, program, effective_settings(extension, project.core, instance.config.settings))
    node = {"instance": instance.address, "program": program,
            "description": extension.programs[program]["description"], **({"url": url} if url else {}),
            "running": [{"process": run.process, "since": run.since}
                        for run in Runs(kernel.database).alive(instance.path, program)],
            "start": _start_line(instance.address, program)}
    return node if kernel.approvals.code_approved(extension) else {**node, "problem": "code_not_approved"}


def _programs(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    project = kernel.project()
    chosen = [project.instance(args["instance"])] if "instance" in args else project.instances.values()
    return {"programs": [_describe(kernel, project, instance, program) for instance in chosen
                         for program in instance.extension.programs]}


def _run(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    project, program = kernel.project(), args["program"]
    instance = project.instance(args["instance"])
    _known(instance, program)
    kernel.approvals.require_code(instance.extension)
    environment = program_environment(project, instance, program,
                                      kernel.secrets.deliver_to_program(instance, program), os.environ)
    code = run_program(project, Runs(kernel.database), instance, program, args.get("arguments", []), environment)
    return {"instance": instance.address, "program": program, "exit_code": code}


_RUN = Command(
    "run", "Run a program of an extension here until it ends or you stop it. Its exit code is that of the command.",
    arguments({"instance": text("Address of the instance."), "program": text("Name of the program; see programs."),
               "arguments": {"type": "array", "items": {"type": "string"},
                             "description": "Words for the program, after `--`."}},
              ["instance", "program"]),
    _run, "cli", positional=("instance", "program", "arguments"))
COMMANDS: tuple[Command, ...] = (
    Command("programs", "List extension programs, whether they run, where to see them and how to start each.",
            arguments({"instance": text("Address of one instance; without it all of them.")}), _programs,
            positional=("instance",)),
    _RUN,
)
