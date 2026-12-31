"""Three-way merge of plain mappings: by entry, then by field; lists merge as sets."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Mapping

from ..io import yaml
from .ops import FieldPath, same

Side = Literal["ours", "theirs"]
# Chooses the value of a field both sides changed, given its name and both entries.
Rule = Callable[[str, Mapping[str, Any], Mapping[str, Any]], Any]


class _Absent:
    """Marks a value that one version does not have."""


ABSENT = _Absent()


@dataclass(frozen=True)
class Conflict:
    """A field that both sides changed differently. An absent value is reported as ``None``."""

    path: FieldPath
    base: Any
    ours: Any
    theirs: Any

    def as_dict(self) -> dict[str, Any]:
        """Describe the conflict for an agent."""
        values = {"base": self.base, "ours": self.ours, "theirs": self.theirs}
        return {"field": ".".join(self.path),
                **{key: None if value is ABSENT else value for key, value in values.items()}}


@dataclass
class Merge:
    """One merge. ``rules`` settle fields that are bookkeeping rather than a decision.

    ``depths`` tells for each top-level key how deep its entries lie: removing an entry that the
    other side changed is a conflict, while inside an entry an absent list or mapping is just an
    empty one. ``whole`` names fields whose mappings are one value.
    """

    prefer: Side = "ours"
    rules: Mapping[str, Rule] = field(default_factory=dict)
    depths: Mapping[str, int] = field(default_factory=dict)
    whole: frozenset[str] = frozenset()
    conflicts: list[Conflict] = field(default_factory=list)

    def run(self, base: dict[str, Any], ours: dict[str, Any], theirs: dict[str, Any]) -> dict[str, Any]:
        """Merge three versions and collect the conflicts, each settled by ``prefer``."""
        return self._mapping((), base, ours, theirs)

    def _mapping(self, path: FieldPath, base: dict[str, Any], ours: dict[str, Any],
                 theirs: dict[str, Any]) -> dict[str, Any]:
        result = {}
        for name in _order(base, ours, theirs):
            versions = [side.get(name, ABSENT) for side in (base, ours, theirs)]
            value = self._value((*path, name), *versions, ours, theirs)
            if value is not ABSENT:
                result[name] = value
        return result

    def _value(self, path: FieldPath, base: Any, ours: Any, theirs: Any, our_entry: dict[str, Any],
               their_entry: dict[str, Any]) -> Any:
        if _equal(ours, theirs) or _equal(base, theirs):
            return ours
        if _equal(base, ours):
            return theirs
        inside = len(path) > self.depths.get(path[0], 1)
        for kind, combine in ((dict, self._mapping), (list, _union)):
            versions = [kind() if value is ABSENT and inside else value for value in (base, ours, theirs)]
            if isinstance(versions[1], kind) and isinstance(versions[2], kind) and path[-1] not in self.whole:
                start = versions[0] if isinstance(versions[0], kind) else kind()
                merged = combine(path, start, versions[1], versions[2])
                return merged if merged or ABSENT not in (ours, theirs) else ABSENT
        if path[-1] in self.rules and inside and ours is not ABSENT and theirs is not ABSENT:
            return self.rules[path[-1]](path[-1], our_entry, their_entry)
        self.conflicts.append(Conflict(path, base, ours, theirs))
        return ours if self.prefer == "ours" else theirs


@dataclass(frozen=True)
class MergeForm:
    """How the files of one kind are taken apart for a merge and written again.

    ``rules``, ``depths`` and ``whole`` are those of :class:`Merge`. ``load`` turns the YAML of a file, empty
    when there was none, into what is merged, and ``render`` the merged content into the text of the
    file, given also our version and the merge. ``recognizes`` tells such a file by its content alone, for
    a file whose instance cannot be read now.
    """

    rules: Mapping[str, Rule] = field(default_factory=dict)
    depths: Mapping[str, int] = field(default_factory=dict)
    whole: frozenset[str] = frozenset()
    load: Callable[[dict[str, Any]], dict[str, Any]] = lambda data: data
    render: Callable[[dict[str, Any], dict[str, Any], Merge], str] = lambda merged, ours, merge: yaml.dump(merged)
    recognizes: Callable[[Mapping[str, Any]], bool] = lambda data: False


def larger(name: str, ours: Mapping[str, Any], theirs: Mapping[str, Any]) -> Any:
    """Settle a field by its larger value: a rule for dates and counters."""
    return max(ours[name], theirs[name])


def _equal(left: Any, right: Any) -> bool:
    if left is ABSENT or right is ABSENT:
        return left is right
    # The order of keys carries meaning for works, and is merged separately.
    return same(left, right) and (not isinstance(left, dict) or _nested_keys(left) == _nested_keys(right))


def _nested_keys(value: Any) -> Any:
    return [(key, _nested_keys(child)) for key, child in value.items()] if isinstance(value, dict) else None


def _has(items: list[Any], wanted: Any) -> bool:
    return any(same(item, wanted) for item in items)


def _union(path: FieldPath, base: list[Any], ours: list[Any], theirs: list[Any]) -> list[Any]:
    """Keep our order, drop what they removed and append what they added."""
    kept = [item for item in ours if _has(theirs, item) or not _has(base, item)]
    return kept + [item for item in theirs if not _has(base, item) and not _has(ours, item)]


def _order(base: dict[str, Any], ours: dict[str, Any], theirs: dict[str, Any]) -> list[str]:
    """Combine the orders of keys. Ours wins unless only they changed the order of common keys."""
    common = base.keys() & ours.keys() & theirs.keys()
    unchanged = [key for key in base if key in common] == [key for key in ours if key in common]
    first, second = (theirs, ours) if unchanged else (ours, theirs)
    result = list(first)
    previous = None
    for key in second:
        if key not in first:
            result.insert(result.index(previous) + 1 if previous is not None else 0, key)
        previous = key
    return result
