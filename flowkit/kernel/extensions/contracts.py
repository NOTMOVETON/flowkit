"""Contracts of skills, operations and state parts, including the defaults from Core."""

from __future__ import annotations

from typing import Any

from ..errors import KernelError
from ..io import yaml
from ..schema import Contract, parse_contract, with_result_fields
from .model import Extension

# Core's files used when a skill does not declare its own inputs or outputs.
CORE_BRIEF = "contracts/brief.yaml"
CORE_RESULT = "contracts/result.yaml"


def load_contract(extension: Extension, relative: str) -> Contract:
    """Read one contract file of an extension."""
    text = extension.read(relative)
    try:
        return parse_contract(yaml.load(text), text)
    except KernelError as exc:
        details = {**exc.details, "extension": extension.ref, "path": relative}
        raise KernelError(exc.code, f"{relative}: {exc.message}", **details) from exc


def _closed(contract: Contract, extension: Extension, relative: str) -> Contract:
    schema = contract.schema
    if schema.get("type") != "object" or schema.get("additionalProperties") is not False:
        raise KernelError("invalid_contract", f"{relative} must declare type: object and additionalProperties: false.",
                          extension=extension.ref, path=relative)
    return contract


def _skill_contract(extension: Extension, skill: str, key: str, core: Extension, default: str) -> Contract:
    declared = extension.manifest["skills"][skill].get(key)
    owner, relative = (extension, declared) if declared else (core, default)
    return _closed(load_contract(owner, relative), owner, relative)


def skill_inputs(extension: Extension, skill: str, core: Extension) -> Contract:
    """The brief of a skill; the Core brief when the skill declares none."""
    return _skill_contract(extension, skill, "inputs", core, CORE_BRIEF)


def skill_outputs(extension: Extension, skill: str, core: Extension) -> Contract:
    """The result of a skill with the implicit result fields; the Core result by default."""
    return with_result_fields(_skill_contract(extension, skill, "outputs", core, CORE_RESULT))


def operation_contract(extension: Extension, operation: str, key: str) -> Contract:
    """The ``inputs`` or ``outputs`` contract of an operation."""
    relative = extension.operations[operation][key]
    return _closed(load_contract(extension, relative), extension, relative)


def declared_settings(extension: Extension, core: Extension) -> dict[str, dict[str, tuple[dict, Any]]]:
    """Collect settings as ``setting -> skill -> (field schema, default)``."""
    settings: dict[str, dict[str, tuple[dict, Any]]] = {}
    for skill in extension.manifest["skills"]:
        contract = skill_inputs(extension, skill, core)
        for setting, default in contract.settings.items():
            settings.setdefault(setting, {})[skill] = (contract.property_schema(setting), default)
    return settings
