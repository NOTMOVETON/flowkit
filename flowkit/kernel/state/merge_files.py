"""Merge the files FlowKit writes: maps, works and other state parts, live or archived."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any, Mapping

from ..io import yaml
from ..project.mapfile import FORMAT, MAP_FILE
from ..storage.map import parse_map
from .merge import ABSENT, Conflict, Merge, Rule, Side
from .work_rules import CLOSED, LIVE, parse_works, works_file


@dataclass(frozen=True)
class Merged:
    """The text of the merged file and the fields that both sides had changed."""

    text: str
    conflicts: list[Conflict]


@dataclass(frozen=True)
class _Format:
    """How one kind of file is taken apart for a merge and written again."""

    rules: Mapping[str, Rule] = field(default_factory=dict)
    depths: Mapping[str, int] = field(default_factory=dict)
    whole: frozenset[str] = frozenset()
    load: Callable[[dict[str, Any]], dict[str, Any]] = lambda data: data
    render: Callable[[dict[str, Any], dict[str, Any], Merge], str] = lambda merged, ours, merge: yaml.dump(merged)


def _larger(name: str, ours: Mapping[str, Any], theirs: Mapping[str, Any]) -> Any:
    return max(ours[name], theirs[name])


def _digest(name: str, ours: Mapping[str, Any], theirs: Mapping[str, Any]) -> Any:
    """Follow the newer edition. If git had to combine the texts, the next check finds the note changed."""
    return (theirs if theirs["edition"] > ours["edition"] else ours)[name]


def _load_map(data: dict[str, Any]) -> dict[str, Any]:
    """Key files by id, because an id is what stays when a file moves."""
    if not data:
        return {}
    content = parse_map(data, MAP_FILE).as_dict()
    return {**content, "files": {node["id"]: {"path": path, **node} for path, node in content["files"].items()}}


def _render_map(merged: dict[str, Any], ours: dict[str, Any], merge: Merge) -> str:
    files: dict[str, dict[str, Any]] = {}
    for note_id, node in merged.get("files", {}).items():
        path = node["path"]
        entry = {key: value for key, value in node.items() if key != "path"}
        if path in files:
            # Both sides registered the same file, each under an id of its own.
            other = files[path]["id"]
            mine = other if ours.get("files", {}).get(other, {}).get("path") == path else note_id
            their = note_id if mine == other else other
            merge.conflicts.append(Conflict(("files", path, "id"), ABSENT, mine, their))
            if note_id != (mine if merge.prefer == "ours" else their):
                continue
        files[path] = entry
    return parse_map({"format": FORMAT, **merged, "files": files}, MAP_FILE).render()


def _load_works(data: dict[str, Any]) -> dict[str, Any]:
    return works_file(parse_works(data, statuses=(*LIVE, *CLOSED), extra=None)) if data else {}


def _render_works(merged: dict[str, Any], ours: dict[str, Any], merge: Merge) -> str:
    return yaml.dump(works_file(merged.get("works") or {}))


_MAP = _Format(rules={"edition": _larger, "digest": _digest}, depths={"files": 2, "folders": 2},
               whole=frozenset({"on_change"}), load=_load_map, render=_render_map)
_WORKS = _Format(rules={"updated": _larger, "closed": _larger}, depths={"works": 2}, load=_load_works,
                 render=_render_works)
_PLAIN = _Format()


def merge_contents(kind: str, base: dict[str, Any], ours: dict[str, Any],
                   theirs: dict[str, Any]) -> tuple[dict[str, Any], list[Conflict]]:
    """Merge three versions of the content of a state part and return it with the conflicts."""
    merge = Merge(rules=_WORKS.rules if kind == "works" else {})
    return merge.run(base, ours, theirs), merge.conflicts


def _format_of(path: str, versions: list[dict[str, Any]]) -> _Format:
    if PurePosixPath(path).name == MAP_FILE:
        return _MAP
    if any("format" in data and "works" in data for data in versions):
        return _WORKS
    return _PLAIN


def merge_texts(base: str, ours: str, theirs: str, path: str, prefer: Side = "ours") -> Merged:
    """Merge three versions of the file at ``path``. An empty text is a file that did not exist."""
    versions = [yaml.load(text, source=f"{path} ({name})") if text.strip() else {}
                for name, text in (("base", base), ("ours", ours), ("theirs", theirs))]
    chosen = _format_of(path, versions)
    merge = Merge(prefer, chosen.rules, chosen.depths, chosen.whole)
    before, mine, their = (chosen.load(data) for data in versions)
    return Merged(chosen.render(merge.run(before, mine, their), mine, merge), merge.conflicts)
