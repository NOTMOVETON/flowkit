"""Commands for user settings, extension rules and the configuration of an instance."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..config import SearchConfig, is_service_address, merge_search
from ..context.routing import Extensions
from ..context.rules import check_rules, describe_rules
from ..errors import KernelError
from ..extensions.contracts import declared_settings
from ..fields import name
from ..io.files import project_lock, write_text
from ..io.paths import join
from ..project.instance import INSTANCE_FILE, check_settings, parse_instance, read_instance_text, set_setting
from ..project.tree import Instance
from ..project.user_rules import UserRulesFile
from ..schema import json_text
from ..search.api import choose_model
from .base import Command, arguments, flag, text
from .consent import ask
from .search_models import pending

if TYPE_CHECKING:
    from ..api import Kernel

_SECRET = "http.key"
_VALUE = {"description": "Value to store, as YAML.", "not": {"type": "null"}}


def _changes(args: dict[str, Any], key: str) -> bool:
    """Check the combination of arguments and tell whether something is stored or removed."""
    unset = args.get("unset", False)
    if ("value" in args or unset) and key not in args or ("value" in args and unset):
        raise KernelError("invalid_request", f"Give {key} with either a value or unset.")
    return "value" in args or unset


def _masked(value: Any, path: str = "") -> Any:
    if isinstance(value, dict):
        return {key: _masked(item, f"{path}.{key}") for key, item in value.items()}
    return "(hidden)" if path.endswith(_SECRET) and value is not None else value


def _config(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    changed: dict[str, Any] = {}
    if _changes(args, "key"):
        before, after = (merge_search(settings.get("search", {}), {}) for settings in (
            kernel.config.load(), kernel.config.changed(args["key"], args.get("value"))))
        _check(kernel, before, after)
        _ask(kernel, args["key"], args.get("value"), before, after)
        kernel.config.set(args["key"], args.get("value"))
        if args["key"].partition(".")[0] == "search":
            changed = pending(kernel)
    if "key" not in args:
        return {"file": str(kernel.config.path), "config": _masked(kernel.config.load())}
    return {"key": args["key"], "value": _masked(kernel.config.get(args["key"]), args["key"]), **changed}


def _check(kernel: Kernel, before: SearchConfig, after: SearchConfig) -> None:
    """Refuse a new value that search could never use.

    A value that was there before is not judged, so it does not stop a change of another setting.
    """
    if after.model is not None and after.model != before.model:
        choose_model(kernel.search_parts.models, after.model)
    url = after.http.get("url")
    if url is not None and url != before.http.get("url") and not is_service_address(url):
        raise KernelError("invalid_value", "search.http.url must be an address with http:// or https:// and a host, "
                          "such as https://example.org/v1/embeddings, without a name or password in it: the key of "
                          "the service belongs into a secret, named in search.http.key_secret.", key="search.http.url")


def _ask(kernel: Kernel, key: str, value: Any, before: SearchConfig, search: SearchConfig) -> None:
    """Show the change, and where note texts may go once it is made."""
    service = search.http.get("url")
    if key == "search.external":
        if search.external:
            ask(kernel, "Allow search to send the text of your notes, and what is searched for, to an external service",
                {"service": service or "the address that search.http.url will name", "when": "you or a project choose "
                 "the remote service with search.semantic: http", "setting": key})
        else:
            ask(kernel, "Stop search from sending the text of your notes to a remote service", {"setting": key})
        return
    action = "Change your settings"
    facts = {"setting": key, "now": _shown(_masked(kernel.config.get(key), key)), "new": _shown(_masked(value, key))}
    if search.external and key.partition(".")[0] == "search":
        action += (". The text of notes may be sent to an external service" if before.external else
                   " and allow search to send the text of your notes to an external service")
        facts["service"] = service or "the one that search.http.url will name"
    ask(kernel, action, facts)


def _shown(value: Any) -> str:
    """Write a setting for a person, on one line."""
    return "not set" if value is None else value if isinstance(value, str) else json_text(value)


def _describe(kernel: Kernel, instance: Instance) -> dict[str, Any]:
    result = {}
    for setting, skills in declared_settings(instance.extension, kernel.core).items():
        node: dict[str, Any] = {}
        if setting in instance.config.settings:
            node["value"] = instance.config.settings[setting]
        result[setting] = {**node, "defaults": {skill: default for skill, (_, default) in skills.items()}}
    return result


def _settings(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    address = args["address"]
    if _changes(args, "name"):
        with project_lock(kernel.root):
            instance = kernel.project().instance(address)
            _known(kernel, instance, args["name"])
            changed = set_setting(read_instance_text(kernel.root, instance.path), args["name"], args.get("value"))
            check_settings(parse_instance(changed), instance.extension, kernel.core)
            write_text(kernel.root, join(instance.path, INSTANCE_FILE), changed)
    instance = kernel.project().instance(address)
    settings = _describe(kernel, instance)
    if "name" in args:
        _known(kernel, instance, args["name"])
        settings = {args["name"]: settings[args["name"]]}
    return {"address": address, "settings": settings}


def _known(kernel: Kernel, instance: Instance, setting: str) -> None:
    known = declared_settings(instance.extension, kernel.core)
    if setting not in known:
        raise KernelError("unknown_setting", f"No skill of {instance.address} has the setting {setting!r}.",
                          setting=setting, known=sorted(known))


def _rules(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    kernel.require_approved()
    project, address = kernel.project(), args["instance"]
    result = {"instance": address, "file": str(kernel.root / project.path_of(address) / INSTANCE_FILE)}
    if args.get("check", False):
        problems, warnings, user_file = check_rules(project, address, kernel.store, kernel.approvals,
                                                    kernel.user.config)
        return {**result, "valid": not problems, "problems": [item.as_dict() for item in problems],
                **({"extension_rules_file": str(user_file)} if user_file is not None else {}),
                **({"warnings": [item.as_dict() for item in warnings]} if warnings else {})}
    return {**result, **describe_rules(project, project.instance(address),
                                       Extensions(project, kernel.store, kernel.approvals, kernel.user.config))}


def _extension_rules(kernel: Kernel, session: str | None, args: dict[str, Any]) -> dict[str, Any]:
    if kernel.has_project:
        kernel.require_approved()
    identifier = name(args["extension"], "extension id")
    if identifier == kernel.core.id:
        extension = kernel.core
    elif kernel.has_project:
        extension = Extensions(kernel.project(), kernel.store, kernel.approvals).load(identifier)
    else:
        extension = kernel.store.load(kernel.store.latest(identifier))
    file = UserRulesFile(kernel.user.config, identifier)
    skill = args.get("skill")
    rules = (file.append(extension, kernel.core, skill, args["add"]) if "add" in args
             else file.load(extension, kernel.core, skill=skill))
    return {"extension": extension.ref, **rules.describe(skill)}


COMMANDS: tuple[Command, ...] = (
    Command("config", "Show or change the settings of this user, for example search.external.",
            arguments({"key": text("Dotted key; without it all settings are shown."), "value": _VALUE,
                       "unset": flag("Remove the key.")}),
            _config, "human", "optional", ("key", "value")),
    Command("settings", "Show or change the setting values of an instance.",
            arguments({"address": text("Instance address."), "name": text("Setting name."), "value": _VALUE,
                       "unset": flag("Return to the default of the extension.")}, ["address"]),
            _settings, positional=("address", "name", "value")),
    Command("rules", "Show the configuration of an instance in effect and where each part comes from, or check "
            "its local and user rules after editing them.",
            arguments({"instance": text("Instance address."),
                       "check": flag("Report problems with local and user rules, also of a broken instance.")},
                      ["instance"]), _rules, positional=("instance",)),
    Command("extension-rules", "Show the user rules for all instances of an extension. Append only on the owner's "
            "explicit request.",
            arguments({"extension": text("Extension id."), "skill": text("Restrict the view or addition to this skill."),
                       "add": text("Text to append to the extension rules or to the selected skill.")}, ["extension"]),
            _extension_rules, project="optional", positional=("extension",)),
)
