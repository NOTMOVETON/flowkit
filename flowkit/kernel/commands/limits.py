"""Keep answers short: how the commands that list things give a part and say how much there is."""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

DEFAULT_LIMIT = 100
MAX_LIMIT = 1000
# Lists inside one item of a list, for example the notes that rely on one note.
_INNER_LIMIT = 20


def paging(default: int = DEFAULT_LIMIT, of: str = "items") -> dict[str, Any]:
    """Return the schemas of the arguments ``limit`` and ``offset``."""
    return {"limit": {"type": "integer", "minimum": 1, "maximum": MAX_LIMIT,
                      "description": f"At most this many {of}; {default} by default."},
            "offset": {"type": "integer", "minimum": 0, "description": f"Leave out this many {of} first."}}


def page(items: Sequence[Any], args: Mapping[str, Any], default: int = DEFAULT_LIMIT) -> list[Any]:
    """Return the part of a list that the arguments ask for."""
    start = args.get("offset", 0)
    return list(items[start:start + args.get("limit", default)])


def cut(name: str, items: Sequence[Any], args: Mapping[str, Any], default: int = DEFAULT_LIMIT) -> dict[str, Any]:
    """Return one page of a list under its name, and ``total`` when there is more than that."""
    shown = page(items, args, default)
    return {name: shown, **({"total": len(items)} if len(shown) < len(items) else {})}


def cut_groups(groups: Mapping[str, Sequence[Any]], args: Mapping[str, Any], default: int) -> dict[str, Any]:
    """Return one page of each list that has items; ``counts`` tells the sizes when something is left out."""
    filled = {name: items for name, items in groups.items() if items}
    shown = {name: page(items, args, default) for name, items in filled.items()}
    counts = {name: len(items) for name, items in filled.items()}
    left_out = any(len(shown[name]) < counts[name] for name in filled)
    return {**{name: items for name, items in shown.items() if items}, **({"counts": counts} if left_out else {})}


def cut_inside(item: Mapping[str, Any]) -> dict[str, Any]:
    """Shorten the lists inside an item and say how many entries are missing in each."""
    result = dict(item)
    for name, value in item.items():
        if isinstance(value, list) and len(value) > _INNER_LIMIT:
            result.update({name: value[:_INNER_LIMIT], f"{name}_not_shown": len(value) - _INNER_LIMIT})
    return result


def summary(items: Iterable[Mapping[str, Any]], attention: Iterable[str], args: Mapping[str, Any],
            default: int) -> dict[str, Any]:
    """Describe the outcome for many notes: all of a few, else counts and those that need attention.

    An item needs attention when it has one of the fields named by ``attention``.
    """
    items, wanted = [cut_inside(item) for item in items], set(attention)
    if len(items) <= args.get("limit", default):
        return {"notes": items}
    counts: dict[str, int] = {}
    for item in items:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    needing = [item for item in items if wanted & item.keys()]
    return {"summary": counts, **cut("notes", needing, {"limit": args.get("limit", default)})}
