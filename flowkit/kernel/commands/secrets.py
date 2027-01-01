"""Commands about the secrets that the code of extensions uses. None of them ever shows the text of one."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..errors import KernelError
from ..extensions.manifest import secret_variable
from ..io.files import project_lock, read_bytes
from ..io.paths import real_path
from ..project.tree import Instance
from ..secrets.api import PLACES, Need, set_command
from .base import Command, arguments, flag, text
from .consent import ask, extension_facts
from .limits import cut_groups, paging

if TYPE_CHECKING:
    from ..api import Kernel

_LIMIT = 50


def _describe(need: Need) -> dict[str, Any]:
    """Describe a need: what it is for, the name bound to it and what is still to be done."""
    problem = {"problem": need.status, "command": need.command} if need.status != "ready" else {}
    if need.unusable is not None:
        problem["message"] = need.unusable.message
    return {"instance": need.instance.address, "need": need.name, "description": need.declared["description"],
            "as": need.declared["as"], "required": need.declared["required"], "secret": need.secret,
            "store": need.file.place if need.file is not None else "missing", "granted": need.granted,
            **need.users, **{key: value for key, value in problem.items() if value is not None}}


def secret_problems(kernel: Kernel, instance: Instance, *, verify_value: bool = True) -> list[dict[str, Any]]:
    """List the needs of an instance that are not met, with the command for a person."""
    return [{"need": need.name, "secret": need.secret, "problem": need.status, "message": problem.message,
             **({"command": need.command} if need.command else {})}
            for need in kernel.secrets.needs(instance, verify_value=verify_value)
            if need.wanted and (problem := need.problem()) is not None]


def _secrets(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    if "path" in args:
        found = kernel.secrets.stores.find(args["path"])
        if found is None:
            raise KernelError("secret_missing", f"No store has a secret {args['path']}. A person can store it in a "
                              f"terminal with: {set_command(args['path'])}", secret=args["path"],
                              command=set_command(args["path"]))
        return {"secret": found.name, "store": found.place, "path": str(found.path)}
    project = kernel.project()
    chosen = [project.instance(args["instance"])] if "instance" in args else list(project.instances.values())
    groups: dict[str, list[Any]] = {
        "needs": [_describe(need) for instance in chosen for need in kernel.secrets.needs(instance)]}
    unusable = []
    for place in PLACES:
        try:
            groups[f"unbound_{place}"] = kernel.secrets.unbound(project.instances.values(), place)
        except KernelError as exc:
            unusable.append({"store": place, "code": exc.code, "message": exc.message})
    return {"needs": [], **cut_groups(groups, args, _LIMIT), **({"unusable_stores": unusable} if unusable else {})}


def _set_secret(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    name, place = args["name"], "user" if args.get("user") else "project"
    path, replaces = kernel.secrets.stores.destination(place, name)
    source = real_path(Path.cwd(), args["from_file"]) if "from_file" in args else None
    ask(kernel, "Replace a secret" if replaces else "Store a secret",
        {"secret": name, "store": f"{place}, {'for all your projects' if place == 'user' else 'for this project'}",
         "file": path, "content": f"the file {source}" if source else "what you type next; it is not shown"})
    content = (read_bytes(source.parent, source.name) if source is not None
               else kernel.enter(f"Value of {name}: ").strip().encode("utf-8"))
    if not content.strip():
        raise KernelError("invalid_value", "A secret cannot be empty. Nothing was stored.")
    if place == "project":
        with project_lock(kernel.root):
            kernel.secrets.stores.save(place, name, content)
    else:
        kernel.secrets.stores.save(place, name, content)
    return {"secret": name, "store": place, "path": str(path), "replaced": replaces}


def _allow_secret(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    instance = kernel.project().instance(args["instance"])
    need = kernel.secrets.need(instance, args["need"])
    file = need.file_to_grant()
    extension, form = instance.extension, need.declared["as"]
    variable = secret_variable(need.name, form)
    ask(kernel, "Give a secret to the code of an extension",
        {"project": kernel.root, "instance": f"{instance.address} ({instance.path})", **extension_facts(extension),
         "code": "may change at any time, because the project uses this folder as it is"
         if extension.origin == "working" else None,
         "need": f"{need.name}: {need.declared['description']}", "secret": need.secret,
         "store": f"{file.place} ({file.path})",
         "given as": f"{'its text' if form == 'value' else 'the path of its file'}, in {variable}"},
        {f"{group} that receive it": [f"{key}: {extension.manifest[group][key]['description']}" for key in keys]
         for group, keys in need.users.items()})
    with project_lock(kernel.root):
        kernel.secrets.allow(need, kernel.project().instance(args["instance"]))
    return {"instance": instance.address, "need": need.name, "secret": need.secret, "store": file.place,
            **need.users, "granted": True}


def _revoke_secret(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    address, need = args["instance"], args["need"]
    path = kernel.project().path_of(address)
    ask(kernel, "Stop giving a secret to the code of an extension",
        {"project": kernel.root, "instance": f"{address} ({path})", "need": need})
    return {"instance": address, "need": need, "granted": False, "changed": kernel.secrets.revoke(path, need)}


_GRANT = arguments({"instance": text("Address of the instance."),
                    "need": text("The need, as its extension names it; see secrets.")}, ["instance", "need"])
COMMANDS: tuple[Command, ...] = (
    Command("secrets", "List the secrets that instances need, whether they are set and allowed, and the names nothing "
            "uses. Never shows a value.",
            arguments({"instance": text("Address of one instance; without it all of them."),
                       "path": text("Name of a secret: give the absolute path of its file, to pass to a program."),
                       **paging(_LIMIT, "entries of each list")}), _secrets, positional=("instance",)),
    Command("set-secret", "Store a secret for this project, typed without being shown or taken from a file.",
            arguments({"name": text("Its name: a relative path such as api-key or service/key.json."),
                       "from_file": text("Copy this file, relative to the current folder, instead of asking for a "
                                         "value."),
                       "user": flag("Store it for all your projects, outside of them.")}, ["name"]),
            _set_secret, "human", "optional", positional=("name",)),
    Command("allow-secret", "Let the operations and programs of an instance use the secret bound to a need, on this "
            "machine.",
            _GRANT, _allow_secret, "human", positional=("instance", "need")),
    Command("revoke-secret", "Withdraw what allow-secret allowed.", _GRANT, _revoke_secret, "human",
            positional=("instance", "need")),
)
