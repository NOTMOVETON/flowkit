"""Commands about the programs of extensions: a person starts them, agents see which there are."""

from __future__ import annotations

import os
from posixpath import normpath
import shlex
from typing import TYPE_CHECKING, Any, Iterator

from ..context.providers import Scope, Section
from ..errors import KernelError
from ..extensions.programs import effective_settings, program_url
from ..programs.launch import flowkit_path, program_environment, run_program
from ..programs.runs import Runs
from ..programs.services import Service, choose, service_id
from ..project.tree import Instance, Project
from .base import Command, arguments, command_line, text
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
    node = {"instance": instance.address, "program": program,
            "description": extension.programs[program]["description"], **({"url": url} if url else {}),
            "running": [{"process": run.process, "since": run.since}
                        for run in Runs(kernel.database).alive(instance.path, program)],
            "service": _is_enabled(kernel, instance.path, program),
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
    kernel.approvals.allow_service(kernel.root, instance.path, instance.address, program, extension)
    try:
        done = manager.enable(Service(
            service, f"FlowKit: {program} of {instance.address} in {kernel.root}", command,
            {name: os.environ[name] for name in _KEPT_VARIABLES if os.environ.get(name)}))
    except KernelError:
        kernel.approvals.revoke_service(kernel.root, instance.path, program)
        raise
    return {"instance": instance.address, "program": program, "service": service, "manager": manager.name,
            "command": shlex.join(command), **done}


def _is_enabled(kernel: Kernel, folder: str, program: str) -> bool:
    service = service_id(str(kernel.root), folder, program)
    return any(manager.enabled(service) for manager in kernel.service_managers)


def _services(kernel: Kernel, project: Project) -> dict[tuple[str, str], str | None]:
    """Return the services of a project by folder and program, with the address the instance had at that time.

    One whose instance is gone is known by what the person allowed.
    """
    found = {(item.path, program): None for item in project.instances.values() for program in item.extension.programs
             if _is_enabled(kernel, item.path, program)}
    return {**found, **{(item["instance"], item["program"]): item["address"]
                        for item in kernel.approvals.services(kernel.root)}}


def _disable_line(folder: str, program: str) -> str:
    """Write the command that removes a service. It names the folder, so it works whatever is connected."""
    given = folder if folder == "." or "/" in folder and folder[0] != "-" else f"./{folder}"
    return command_line(_DISABLE, {"instance": given, "program": program})


def services_left(kernel: Kernel, project: Project, address: str) -> dict[str, Any]:
    """Say which services outlive an instance that is about to leave the project, and how a person ends them."""
    folder = project.path_of(address)
    programs = sorted(program for place, program in _services(kernel, project) if place == folder)
    if not programs:
        return {}
    return {"services_left": {
        "programs": programs, "commands": [_disable_line(folder, program) for program in programs],
        "hint": "The service manager still keeps these programs, but cannot start them again without the instance. "
                "Only a person can remove the services, with these commands."}}


def _folder_of_service(kernel: Kernel, project: Project, given: str, program: str) -> str:
    """Return the folder of the instance whose service a person means by its address, a former one or the folder.

    The address of a connected instance means this instance. What else might be meant is only named.
    """
    services, folder, by_address = _services(kernel, project), normpath(given), "/" not in given
    here = next((path for path, address in project.addresses.items() if address == given), None) if by_address else None
    # What was allowed before FlowKit noted the folder is known only by asking for it.
    if here is not None and ((here, program) in services or _is_enabled(kernel, here, program)):
        return here
    found = sorted(place for (place, name), former in services.items() if name == program and (
        place == folder or by_address and given == former))
    if not found and _is_enabled(kernel, folder, program):
        found = [folder]
    if len(found) == 1 and here is None:
        return found[0]
    if found:
        commands = [_disable_line(place, program) for place in found]
        raise KernelError("invalid_request", f"{given} is not clear: " + (
            "the connected instance of this address has no such service, but another folder has. " if here is not None
            else "several folders have such a service. ") + f"Name the folder: {' or '.join(commands)}",
            commands=commands)
    place = folder if here is None else here
    address = project.addresses.get(place)
    if address in project.instances and program in project.instances[address].extension.programs:
        return place
    commands = [_disable_line(*key) for key in sorted(services)]
    known = (f"The services of this project end with: {'; '.join(commands)}" if commands else
             "None is noted for this project. If the instance is gone, give the folder it had.")
    raise KernelError("unknown_instance" if address is None else "unknown_program",
                      f"No service keeps {program} of {given} running. {known}", instance=given, program=program,
                      commands=commands)


def _disable(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    program = args["program"]
    folder = _folder_of_service(kernel, kernel.project(), args["instance"], program)
    service = service_id(str(kernel.root), folder, program)
    kernel.approvals.revoke_service(kernel.root, folder, program)
    changed = [manager.disable(service) for manager in kernel.service_managers]
    return {"instance": args["instance"], "path": folder, "program": program, "service": service,
            "changed": any(changed)}


_PROGRAM = {"instance": text("Address of the instance."), "program": text("Name of the program; see programs.")}
_RUN = Command(
    "run", "Run a program of an extension here until it ends or you stop it. Its exit code is that of the command.",
    arguments({**_PROGRAM, "arguments": {"type": "array", "items": {"type": "string"},
                                         "description": "Words for the program, after `--`."}},
              ["instance", "program"]),
    _run, "human", positional=("instance", "program", "arguments"), standing=_is_service)
_DISABLE = Command(
    "service-disable", "Stop such a program and remove its service.",
    arguments({**_PROGRAM, "instance": text("Address of the instance. For one that is gone, the address or the folder "
                                            "it had; ./name is always a folder.")}, ["instance", "program"]),
    _disable, "human", positional=("instance", "program"))
COMMANDS: tuple[Command, ...] = (
    Command("programs", "List the programs of extensions that a person can start, whether they run, where to see "
            "them, and the command that starts each.",
            arguments({"instance": text("Address of one instance; without it all of them.")}), _programs,
            positional=("instance",)),
    _RUN,
    Command("service-enable", "Let the service manager of your system keep a program running.",
            arguments(_PROGRAM, ["instance", "program"]), _enable, "human", positional=("instance", "program")),
    _DISABLE,
)
