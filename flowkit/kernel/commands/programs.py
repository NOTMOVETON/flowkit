"""Commands about the programs of extensions: a person starts them, agents see which there are."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Iterator

from ..context.providers import Scope, Section
from ..errors import KernelError
from ..extensions.programs import effective_settings, program_url
from ..programs.launch import flowkit_path, program_environment, run_program
from ..programs.runs import Runs
from ..programs.services import Service, choose, service_id
from ..project.tree import Instance, Project
from .base import Command, arguments, command_line, text
from .consent import ask, extension_facts
from .storage import ATTENTION_ORDER

if TYPE_CHECKING:
    from ..api import Kernel

PROGRAMS_ORDER = ATTENTION_ORDER + 20
# What a service needs of the shell of the person: the same programs, and the same folders of FlowKit.
_KEPT_VARIABLES = ("PATH", "FLOWKIT_HOME")


def setup(kernel: Kernel) -> None:
    """Join the kernel: the entry of an instance says that there are programs."""
    kernel.providers.register("programs", _section, order=PROGRAMS_ORDER)


def _section(kernel: Kernel, session: str, scope: Scope) -> Iterator[Section]:
    if scope.kind == "instance" and scope.instance is not None and scope.instance.extension.programs:
        names = ", ".join(f"`{name}`" for name in scope.instance.extension.programs)
        yield Section("list", f"Programs that only a person starts: {names}. See `programs {scope.instance.address}`.")


def _known(instance: Instance, program: str) -> None:
    if program not in instance.extension.programs:
        raise KernelError("unknown_program", f"{instance.extension.id} has no program {program!r}.", program=program,
                          instance=instance.address, known=sorted(instance.extension.programs))


def _start_line(instance: str, program: str) -> str:
    return command_line(_RUN, {"instance": instance, "program": program})


def _describe(kernel: Kernel, project: Project, instance: Instance, program: str) -> dict[str, Any]:
    extension = instance.extension
    url = program_url(extension, program, effective_settings(extension, project.core, instance.config.settings))
    service = service_id(str(kernel.root), instance.path, program)
    node = {"instance": instance.address, "program": program,
            "description": extension.programs[program]["description"], **({"url": url} if url else {}),
            "running": [{"process": run.process, "since": run.since}
                        for run in Runs(kernel.database).alive(instance.path, program)],
            "service": any(manager.enabled(service) for manager in kernel.service_managers),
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


def _is_service(kernel: Kernel, args: dict[str, Any]) -> bool:
    """Tell whether a person let the service manager start exactly this."""
    if "arguments" in args:
        return False
    try:
        instance = kernel.project().instance(args["instance"])
        return kernel.approvals.service_allowed(kernel.root, instance.path, args["program"], instance.extension)
    except KernelError:
        return False


def _enable(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    instance, program = kernel.project().instance(args["instance"]), args["program"]
    _known(instance, program)
    extension = instance.extension
    kernel.approvals.require_code(extension)
    manager = choose(kernel.service_managers, _start_line(instance.address, program))
    service = service_id(str(kernel.root), instance.path, program)
    running = Runs(kernel.database).alive(instance.path, program)
    if running and not manager.enabled(service) and not extension.programs[program]["several"]:
        raise KernelError("program_running", f"{program} already runs as process {running[0].process}. Stop it "
                          "first, so that the service can start it.", program=program, process=running[0].process)
    command = (flowkit_path(os.environ), "run", instance.address, program, "--root", str(kernel.root))
    ask(kernel, "Keep a program running: start it now and whenever you log in",
        {"project": kernel.root, "instance": f"{instance.address} ({instance.path})", **extension_facts(extension),
         "program": f"{program}: {extension.programs[program]['description']}", "service manager": manager.name,
         "command": " ".join(command)})
    kernel.approvals.allow_service(kernel.root, instance.path, program, extension)
    try:
        done = manager.enable(Service(
            service, f"FlowKit: {program} of {instance.address} in {kernel.root}", command,
            {name: os.environ[name] for name in _KEPT_VARIABLES if os.environ.get(name)}))
    except KernelError:
        kernel.approvals.revoke_service(kernel.root, instance.path, program)
        raise
    return {"instance": instance.address, "program": program, "service": service, "manager": manager.name, **done}


def _disable(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    program, project = args["program"], kernel.project()
    known = args["instance"] in project.addresses.values()
    # An instance may be gone already; its service is still known by the folder.
    folder = project.path_of(args["instance"]) if known else args["instance"].rstrip("/")
    ask(kernel, "Stop keeping a program running", {"project": kernel.root, "folder": folder, "program": program})
    service = service_id(str(kernel.root), folder, program)
    kernel.approvals.revoke_service(kernel.root, folder, program)
    changed = [manager.disable(service) for manager in kernel.service_managers]
    return {"instance": args["instance"], "program": program, "service": service, "changed": any(changed)}


_PROGRAM = {"instance": text("Address of the instance."), "program": text("Name of the program; see programs.")}
_RUN = Command(
    "run", "Run a program of an extension here until it ends or you stop it. Its exit code is that of the command.",
    arguments({**_PROGRAM, "arguments": {"type": "array", "items": {"type": "string"},
                                         "description": "Words for the program, after `--`."}},
              ["instance", "program"]),
    _run, "human", positional=("instance", "program", "arguments"), standing=_is_service)
COMMANDS: tuple[Command, ...] = (
    Command("programs", "List the programs of extensions that a person can start, whether they run, where to see "
            "them, and the command that starts each.",
            arguments({"instance": text("Address of one instance; without it all of them.")}), _programs,
            positional=("instance",)),
    _RUN,
    Command("service-enable", "Let the service manager of your system keep a program running.",
            arguments(_PROGRAM, ["instance", "program"]), _enable, "human", positional=("instance", "program")),
    Command("service-disable", "Stop such a program and remove its service.",
            arguments({**_PROGRAM, "instance": text("Address of the instance, or the folder it had.")},
                      ["instance", "program"]), _disable, "human", positional=("instance", "program")),
)
