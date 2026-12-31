"""Operations of the ``set`` command and the values they work on."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import json
import re
from typing import Any, Iterable, Literal, Mapping

from ..errors import KernelError
from ..io import yaml

FieldPath = tuple[str, ...]
_OPERATION = re.compile(r"(?P<field>[^=\s]+?)(?P<sign>[+-]?)=(?P<value>.*)", re.DOTALL)
_ACTIONS: Mapping[str, Literal["set", "add", "remove"]] = {"": "set", "+": "add", "-": "remove"}


@dataclass(frozen=True)
class Op:
    """One change of one field. A ``set`` to ``None`` clears the field."""

    path: FieldPath
    action: Literal["set", "add", "remove"]
    value: Any

    @property
    def field(self) -> str:
        """The field as an agent writes it."""
        return ".".join(self.path)


def parse_op(text: str, *, nested: bool) -> Op:
    """Read ``field=value``, ``field+=item``, ``field-=item`` or ``field=``.

    With ``nested`` a dot in the field leads into inner mappings.
    """
    match = _OPERATION.fullmatch(text)
    if match is None:
        raise KernelError("invalid_request", f"Expected field=value, field+=item, field-=item or field=, not {text!r}.",
                          operation=text)
    path = tuple(match["field"].split(".")) if nested else (match["field"],)
    if not all(path):
        raise KernelError("invalid_request", f"Empty name in the field {match['field']!r}.", operation=text)
    value = _value(match["value"], match["field"])
    action = _ACTIONS[match["sign"]]
    if value is None and action != "set":
        raise KernelError("invalid_request", f"Give an item: {match['field']}{match['sign']}=<item>.", operation=text)
    return Op(path, action, value)


def _value(text: str, field: str) -> Any:
    """Read a value: text as it was written, unless it clearly is something else in YAML."""
    bare = text.strip()
    if not bare:
        return None
    quoted = len(bare) > 1 and bare[0] == bare[-1] and bare[0] in "'\""
    if not quoted and bare[0] not in "[{" and not yaml.is_literal(bare):
        return text
    try:
        value = yaml.load_value(bare)
    except KernelError as exc:
        raise KernelError("invalid_yaml", f"The value of {field} begins like a list, a mapping or quoted text but is "
                          f"not valid YAML. If it is plain text, put all of it in quotes. {exc.message}",
                          field=field) from exc
    if quoted and not isinstance(value, str):
        raise KernelError("invalid_yaml", f"The value of {field} is not one quoted text. Put all of it in quotes.",
                          field=field)
    return value


def identity(value: Any) -> str:
    """Write a value so that equal YAML values, and only they, give equal texts."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def same(left: Any, right: Any) -> bool:
    """Compare values without mixing up ``1``, ``1.0`` and ``true``."""
    return identity(left) == identity(right)


def is_empty(value: Any) -> bool:
    """Tell whether a field holds nothing that could be lost."""
    return value is None or (isinstance(value, (str, list, dict)) and not value)


def differences(before: Any, after: Any, path: FieldPath = ()) -> dict[FieldPath, Any]:
    """Return the smallest fields in which two contents differ with their new values, ``None`` for removed ones."""
    if isinstance(before, dict) and isinstance(after, dict) and before and after:
        return {place: value for name in dict.fromkeys((*before, *after))
                for place, value in differences(before.get(name), after.get(name), (*path, name)).items()}
    return {} if same(before, after) else {path: after}


def pick(value: Any, path: Iterable[str]) -> Any:
    """Return what lies at a path, or ``None``."""
    for name in path:
        if not isinstance(value, dict) or name not in value:
            return None
        value = value[name]
    return value


def _put(entry: dict[str, Any], path: FieldPath, value: Any) -> None:
    for name in path[:-1]:
        if value is None and name not in entry:
            return
        entry = entry.setdefault(name, {})
        if not isinstance(entry, dict):
            raise KernelError("invalid_value", f"{name} in {'.'.join(path)} is not a mapping.", field=".".join(path))
    if value is None:
        entry.pop(path[-1], None)
    else:
        entry[path[-1]] = value


def apply(ops: Iterable[Op], entry: Mapping[str, Any]) -> dict[str, Any]:
    """Return a changed copy of the fields. Adding a present item or removing an absent one does nothing."""
    result = deepcopy(dict(entry))
    for op in ops:
        if op.action == "set":
            _put(result, op.path, op.value)
            continue
        current = pick(result, op.path)
        if current is not None and not isinstance(current, list):
            raise KernelError("invalid_value", f"{op.field} is not a list. Use {op.field}=<value>.", field=op.field)
        items = [item for item in current or [] if op.action == "add" or not same(item, op.value)]
        if op.action == "add" and not any(same(item, op.value) for item in items):
            items.append(op.value)
        if current is not None or items:
            _put(result, op.path, items)
    return result
