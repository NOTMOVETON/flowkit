"""How a manifest declares state parts. The kinds themselves belong to :mod:`flowkit.kernel.state`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from ..errors import KernelError
from ..fields import fields, mapping, name, string
from ..io.paths import relative_path
from .model import CORE_ID


@dataclass(frozen=True)
class PartForm:
    """What the declaration of a part of one kind holds besides ``kind`` and ``file``.

    ``contract`` is the field that names its contract file. With ``described`` the declaration may
    describe more fields of a record under ``fields``. ``include`` is the name by which extensions other
    than Core have to include such a part instead of declaring it. ``file`` is the usual name of
    its file, by default that of the part.
    """

    contract: str | None = None
    described: bool = False
    include: str | None = None
    file: str | None = None


Forms = Mapping[str, PartForm]


def parse_state(value: object, extension_id: str, forms: Forms) -> dict[str, dict]:
    """Read ``state`` of a manifest. ``forms`` holds the known kinds of parts by name."""
    parts: dict[str, dict] = {}
    files: set[str] = set()
    for part, declared in mapping(value, "state").items():
        label = f"state part {name(part, 'state part')}"
        node = (_included(declared, label, forms) if extension_id != CORE_ID and _includes(declared, forms)
                else _declared(declared, label, extension_id, forms))
        usual = forms[node["kind"]].file or f"{part}.yaml"
        node["file"] = relative_path(node.get("file", usual), f"{label} file")
        if node["file"] == "." or node["file"] in files:
            raise KernelError("invalid_manifest", f"{label} needs a file of its own.", field=label)
        files.add(node["file"])
        parts[part] = node
    return parts


def _shared(forms: Forms) -> dict[str, str]:
    """Return the kinds that are included, by the name to include."""
    return {form.include: kind for kind, form in forms.items() if form.include is not None}


def _includes(declared: object, forms: Forms) -> bool:
    return "include" in declared if isinstance(declared, dict) else (isinstance(declared, str)
                                                                     and declared in _shared(forms))


def _included(value: object, label: str, forms: Forms) -> dict[str, Any]:
    """Read ``core.works`` or ``{include: core.works, fields: {name: description}}``."""
    declared = {"include": value} if isinstance(value, str) else mapping(value, label)
    shared, wanted = _shared(forms), declared["include"]
    if not isinstance(wanted, str) or wanted not in shared:
        raise KernelError("invalid_manifest", f"{label} can only include {', '.join(shared)}.", field=label)
    kind = shared[wanted]
    fields(declared, ("include", *_describing(forms[kind])), label, required=("include",))
    return {"kind": kind, "include": wanted, **_described(declared, label)}


def _declared(value: object, label: str, extension_id: str, forms: Forms) -> dict[str, Any]:
    """Read ``{kind: ...}`` with the fields that the kind needs."""
    node = dict(mapping(value, label))
    kind = node.get("kind")
    if not isinstance(kind, str) or kind not in forms:
        raise KernelError("invalid_manifest", f"{label} needs a kind: {', '.join(forms)}.", field=label)
    form = forms[kind]
    if form.include is not None and extension_id != CORE_ID:
        raise KernelError("invalid_manifest", f"Include a part of the kind {kind} as {form.include}.", field=label)
    required = ("kind", form.contract) if form.contract else ("kind",)
    fields(node, ("file", *required, *_describing(form)), label, required=required)
    if form.contract:
        string(node[form.contract], f"{label} {form.contract}")
    return {**node, **_described(node, label)} if form.described else node


def _describing(form: PartForm) -> tuple[str, ...]:
    return ("fields",) if form.described else ()


def _described(node: Mapping[str, Any], label: str) -> dict[str, Any]:
    """Return the additional fields of a record that a declaration describes."""
    extra = {name(key, f"{label} field"): string(about, f"{label} field {key}")
             for key, about in mapping(node.get("fields"), f"{label} fields").items()}
    return {"fields": extra} if extra else {}
