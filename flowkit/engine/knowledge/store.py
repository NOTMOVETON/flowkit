"""Immutable note editions. The public dispatcher holds the project publication lock."""

from __future__ import annotations

import re
from collections.abc import Iterator

from ..files import dump_yaml, list_entries, load_yaml, read_text, write_text
from ..model import EngineError, Project
from .contracts import HEADER, UUID, VERSION

_BASE_TYPE = "core.note@0.3.9"
_BASE_RELATIONS = {
    f"core.{name}@0.3.0"
    for name in ("about", "based_on", "part_of", "requires", "refines", "illustrates")
}


def _require_enabled(project: Project, address: str) -> None:
    instance = project.instances.get(address)
    if instance is None or instance.config.get("notes", True) is not True:
        raise EngineError("notes_unavailable", "This collection is unavailable.")


def enabled_instances(project: Project, args: dict) -> list[str]:
    """Accept an exact address or the enabled instances under a declared space."""
    if ("instance" in args) == ("space" in args):
        raise EngineError("invalid_scope", "Select exactly one instance or space.")
    if "instance" in args:
        _require_enabled(project, args["instance"])
        return [args["instance"]]
    space = args["space"]
    if space not in project.spaces:
        raise EngineError("notes_unavailable", "This collection is unavailable.")
    return sorted(
        address for address, instance in project.instances.items()
        if address.startswith(space + ".") and instance.config.get("notes", True) is True
    )


def _latest(project: Project, instance: str, note_id: str) -> int:
    entries = list_entries(project.root, f"notes/{instance}/{note_id}")
    count = highest = 0
    for name in entries:
        if not name.endswith(".md"):
            continue
        if not re.fullmatch(VERSION, name[:-3]):
            raise EngineError("invalid_note", "Malformed note edition name.", id=note_id)
        count += 1
        highest = max(highest, int(name[:-3]))
    # Canonical, unique positive edition numbers have no gaps iff count == highest.
    if count != highest:
        raise EngineError("invalid_note", "Note history has a missing edition.", id=note_id)
    return highest


def _read(project: Project, instance: str, note_id: str, version: int) -> dict:
    path = f"notes/{instance}/{note_id}/{version}.md"
    text = read_text(project.root, path, reject_hardlinks=True)
    header, separator, body = text[4:].partition("\n---\n")
    if not text.startswith("---\n") or not separator or not body.strip():
        raise EngineError("invalid_note", "Expected YAML front matter and Markdown.", path=path)
    data = load_yaml(header, source=path)
    if (not HEADER.is_valid(data) or data["id"] != note_id
            or type(data["version"]) is not int or data["version"] != version
            or not _integer_targets(data["relations"])):
        raise EngineError("invalid_note", "Invalid note metadata or edition identity.", path=path)
    return {**data, "body": body, "instance": instance, "ref": f"{note_id}@{version}"}


def _integer_targets(links: list[dict]) -> bool:
    # JSON Schema's integer type also accepts integral floats. Note addresses do not.
    return all(type(link["target"].get("version", 1)) is int for link in links)


def load_note(project: Project, instance: str, ref: str) -> dict:
    _require_enabled(project, instance)
    if not re.fullmatch(rf"{UUID}(?:@{VERSION})?", ref):
        raise EngineError("invalid_ref", "Use a lowercase note UUID or exact UUID@version.")
    note_id, _, number = ref.partition("@")
    latest = _latest(project, instance, note_id)
    version = int(number) if number else latest
    if not version or version > latest:
        raise EngineError("note_not_found", "No such note edition in this collection.", ref=ref)
    return _read(project, instance, note_id, version)


def current_notes(project: Project, instance: str) -> Iterator[dict]:
    _require_enabled(project, instance)
    for note_id in list_entries(project.root, f"notes/{instance}"):
        if re.fullmatch(UUID, note_id):
            version = _latest(project, instance, note_id)
            if version:
                yield _read(project, instance, note_id, version)


def _check_links(project: Project, instance: str, header: dict) -> None:
    ontology = project.instances[instance].package.manifest.get("ontology", {})
    if header["type"] != _BASE_TYPE and header["type"] not in ontology.get("types", {}):
        raise EngineError("unknown_type", "Choose a note type declared by this extension or Core.")
    for link in header["relations"]:
        kind = link["relation"]
        if kind not in _BASE_RELATIONS and kind not in ontology.get("relations", {}):
            raise EngineError("unknown_relation", "Choose a relation declared by this extension or Core.")
        target = link["target"]
        if target["kind"] == "instance":
            _require_enabled(project, target["id"])
        else:
            load_note(project, instance, f"{target['id']}@{target['version']}")


def save_note(project: Project, args: dict) -> dict:
    instance = args["instance"]
    _require_enabled(project, instance)
    note_id = args["id"]
    expected = args["expected_version"]
    latest = _latest(project, instance, note_id)
    version = expected + 1
    conflict = EngineError("version_conflict", "Reconcile the latest note before saving.",
                           current_version=latest)
    if latest not in (expected, version):
        raise conflict

    base = _read(project, instance, note_id, expected) if expected else {}
    header = {
        "id": note_id,
        "version": version,
        "type": args.get("type", base.get("type", _BASE_TYPE)),
        "relations": args.get("relations", base.get("relations", [])),
    }
    if "human_accepted" in args:
        header["human_accepted"] = args["human_accepted"]
    if not _integer_targets(header["relations"]):
        raise EngineError("invalid_ref", "A target version must be an integer.")
    receipt = {"instance": instance, "ref": f"{note_id}@{version}", "version": version}
    if latest == version:
        # Derive defaults from the original base on retries, never from the proposed result.
        if _read(project, instance, note_id, latest) != {**header, **receipt, "body": args["body"]}:
            raise conflict
        return {**receipt, "mutation": {"status": "replayed"}}
    if base and base["type"] != header["type"]:
        raise EngineError("note_type_conflict", "Keep the original type when revising a note.")
    _check_links(project, instance, header)
    text = "---\n" + dump_yaml(header).rstrip("\n") + "\n---\n" + args["body"]
    write_text(project.root, f"notes/{instance}/{note_id}/{version}.md", text, exclusive=True)
    return {**receipt, "mutation": {"status": "saved"}}
