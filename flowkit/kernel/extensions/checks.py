"""Load an extension folder and check that everything it declares really exists."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from ..errors import KernelError
from ..io.files import read_yaml
from ..schema import Contract
from .assemblies import section_leaves, sections, used_assemblies
from .contracts import load_contract, operation_contract, skill_inputs, skill_outputs
from .manifest import parse_external, parse_manifest, satisfies
from .model import CORE_ID, MANIFEST_FILE, Extension, Origin
from .programs import check_program
from .state_parts import Forms
from .templates import NO_BRIEF, check_template

# What FlowKit passes to the operation of a change rule and to ``migrate``.
RULE_INPUTS = ("path", "id", "event", "edition")
MIGRATE_INPUTS = ("from", "to")


def load_extension(folder: Path, origin: Origin, *, forms: Forms, core: Extension | None = None,
                   digest: str | None = None, modified: bool = False) -> Extension:
    """Read, validate and return the extension in ``folder``. Core is loaded without ``core``.

    ``forms`` holds what the known kinds of state parts are declared with.
    """
    manifest = parse_manifest(read_yaml(folder, MANIFEST_FILE), forms)
    extension = Extension(manifest["id"], manifest["version"], folder, manifest, origin, digest, modified)
    core = core or extension
    requirement = manifest["requires"].get(CORE_ID)
    if requirement and not satisfies(core.version, requirement):
        raise KernelError("core_incompatible", f"{extension.ref} needs Core {requirement}; this FlowKit has "
                          f"{core.version}.", extension=extension.ref, required=requirement, core=core.version)
    check_extension(extension, core, forms)
    return extension


def check_extension(extension: Extension, core: Extension, forms: Forms) -> None:
    """Check files, contracts, handlers, programs, assemblies and references into Core."""
    inputs = {skill: skill_inputs(extension, skill, core) for skill in extension.manifest["skills"]}
    _check_skills(extension, core, inputs)
    operation_inputs = {}
    for operation, node in extension.operations.items():
        operation_inputs[operation] = operation_contract(extension, operation, "inputs", core)
        operation_contract(extension, operation, "outputs", core)
        extension.read(node["handler"])
    for program in extension.programs:
        check_program(extension, program, core)
    for node in extension.manifest["state"].values():
        contract = forms[node["kind"]].contract
        if contract:
            load_contract(extension, node[contract])
    for node in extension.manifest["types"].values():
        if "template" in node:
            extension.read(node["template"])
    for label, section in sections(extension.manifest):
        used_assemblies(extension, section, core, label)
    _check_texts(extension, core, {skill: contract.schema for skill, contract in inputs.items()})
    _check_passed_inputs(extension, operation_inputs)
    _check_definitions(extension, core)


def _check_skills(extension: Extension, core: Extension, inputs: Mapping[str, Contract]) -> None:
    for skill, node in extension.manifest["skills"].items():
        skill_outputs(extension, skill, core)
        for alias, route in node["use"].items():
            if parse_external(route["target"]) is not None:
                continue
            known = inputs[route["target"]].caller_schema.get("properties", {})
            unknown = [item for item in route["required_inputs"] if item not in known]
            if unknown:
                raise KernelError("invalid_use", f"skill {skill} use {alias} requires undeclared inputs: "
                                  f"{', '.join(unknown)}.", field=f"skill {skill} use {alias}", fields=unknown)


def _check_passed_inputs(extension: Extension, contracts: Mapping[str, Contract]) -> None:
    """Check that the operations FlowKit itself calls accept what it passes to them."""
    manifest = extension.manifest
    calls = [(f"type {key} on_change", node["on_change"]["operation"], RULE_INPUTS)
             for key, node in manifest["types"].items() if "operation" in node.get("on_change", ())]
    if "migrate" in manifest:
        calls.append(("migrate", manifest["migrate"], MIGRATE_INPUTS))
    for label, operation, passed in calls:
        if problem := _input_problem(contracts[operation], operation, passed):
            message, fields = problem
            raise KernelError("invalid_manifest", f"{label}: {message}", field=label, operation=operation,
                              fields=fields)


def _input_problem(contract: Contract, operation: str, passed: tuple[str, ...]) -> tuple[str, list[str]] | None:
    """Describe the mismatch between the names passed by FlowKit and an operation's input names."""
    schema = contract.caller_schema
    refused = [] if "patternProperties" in schema else sorted(set(passed) - schema.get("properties", {}).keys())
    lacking = sorted(set(schema.get("required", ())) - {*passed, *contract.settings})
    if not (refused or lacking):
        return None
    reasons = [f"{text} {', '.join(names)}"
               for text, names in (("does not have", refused), ("also requires", lacking)) if names]
    return (f"FlowKit calls {operation} with the inputs {', '.join(passed)}, "
            f"but its contract {' and '.join(reasons)}.", [*refused, *lacking])


class RuleInputChecks:
    """Check declared operations of change rules, reading a contract once per check or report."""

    def __init__(self, core: Extension) -> None:
        self._core = core
        self._problems: dict[tuple[Path, str], tuple[str, list[str]] | None] = {}

    def problem(self, extension: Extension, operation: str) -> tuple[str, list[str]] | None:
        """Return a message and field names if a declared operation is incompatible with a change rule."""
        key = extension.root, operation
        if key not in self._problems:
            contract = operation_contract(extension, operation, "inputs", self._core)
            self._problems[key] = _input_problem(contract, operation, RULE_INPUTS)
        return self._problems[key]


def _check_texts(extension: Extension, core: Extension, inputs: Mapping[str, dict]) -> None:
    """Check ``{{task.<field>}}`` in every text against the contract it is filled from, and that no text of a route
    shows state, which is private to the skills of one extension."""
    manifest = extension.manifest

    def check(section: dict, schema: Mapping[str, Any], label: str, *, route: bool = False) -> None:
        for leaf in section_leaves(extension, section, core, label):
            if route and leaf.state:
                raise KernelError("invalid_assembly", f"{label} uses {leaf.content}, but a text that goes with a route "
                                  "cannot show state. Use it in the instructions of a skill.", field=label)
            if leaf.template:
                check_template(leaf.content, schema, f"{label}: {leaf.where}" if leaf.where != label else label)

    if "entry" in manifest:
        check(manifest["entry"], NO_BRIEF, "entry")
    for skill, node in manifest["skills"].items():
        check(node["instructions"], inputs[skill], f"skill {skill} instructions")
        if "delegation" in node:
            check(node["delegation"]["context"], inputs[skill], f"skill {skill} delegation")
        for alias, route in node["use"].items():
            label = f"skill {skill} use {alias}"
            if "assemble" in route:
                check({"assemble": route["assemble"]}, inputs[skill], label, route=True)
            if "instructions" in route:
                # The contract of another extension is known only when the route is opened.
                check(route["instructions"], inputs.get(route["target"], {}), f"{label} instructions", route=True)


def _check_definitions(extension: Extension, core: Extension) -> None:
    if extension.id != CORE_ID:
        for group in ("types", "relations"):
            repeated = sorted(extension.manifest[group].keys() & core.manifest[group].keys())
            if repeated:
                raise KernelError("invalid_manifest", f"Core already defines these {group}: {', '.join(repeated)}.",
                                  field=group, names=repeated)
    for relation, node in extension.manifest["relations"].items():
        for item in (*node.get("from", ()), *node.get("to", ())):
            owner, dot, target = item.partition(".")
            if dot and target not in core.manifest["types"]:
                raise KernelError("invalid_manifest", f"relation {relation} names unknown Core type {item!r}.",
                                  field=f"relation {relation}")
