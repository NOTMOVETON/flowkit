"""Merge the files FlowKit writes: maps, and state parts, live or archived, as their kinds say."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import PurePosixPath
from typing import Any, Mapping

from ..errors import KernelError
from ..io import yaml
from ..project.mapfile import FORMAT, MAP_FILE
from ..storage.api import parse_map
from .api import Merged
from .merge import ABSENT, Conflict, Merge, MergeForm, Side, larger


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


_MAP = MergeForm(rules={"edition": larger, "digest": _digest}, depths={"files": 2, "folders": 2},
                 whole=frozenset({"on_change"}), load=_load_map, render=_render_map)


def merge_contents(form: MergeForm, base: dict[str, Any], ours: dict[str, Any],
                   theirs: dict[str, Any]) -> tuple[dict[str, Any], list[Conflict]]:
    """Merge three versions of the content of a state part and return it with the conflicts."""
    merge = Merge(rules=form.rules, whole=form.whole)
    return merge.run(base, ours, theirs), merge.conflicts


def merge_texts(base: str, ours: str, theirs: str, path: str, prefer: Side = "ours", *,
                declared: MergeForm | None = None, known: Iterable[MergeForm] = ()) -> Merged:
    """Merge three versions of the file at ``path``. An empty text is a file that did not exist.

    ``declared`` is the form of the state part that lies there or whose closed works do. Without it one
    of the ``known`` forms may recognize the file.
    """
    versions = [yaml.load(text, source=f"{path} ({name})") if text.strip() else {}
                for name, text in (("base", base), ("ours", ours), ("theirs", theirs))]
    form = _MAP if PurePosixPath(path).name == MAP_FILE else declared or next(
        (item for item in known if any(map(item.recognizes, versions))), MergeForm())
    merge = Merge(prefer, form.rules, form.depths, form.whole)
    before, mine, their = (form.load(data) for data in versions)
    merged = merge.run(before, mine, their)
    try:
        text = form.render(merged, mine, merge)
    except KernelError as exc:
        if exc.code != "work_cycle":
            raise
        raise KernelError(exc.code, f"{path}: {exc.message}", path=path, **exc.details) from exc
    return Merged(text, merge.conflicts)
