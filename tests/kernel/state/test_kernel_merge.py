"""Three-way merge of maps, works, archives and other parts."""

import pytest
import yaml

from flowkit.kernel.errors import KernelError
from flowkit.kernel.state.merge import Merge
from flowkit.kernel.state.merge_files import merge_texts
from flowkit.kernel.state.works import WorksKind

DIGESTS = {name: "sha256:" + name * 64 for name in "abcd"}


def works(**records):
    return yaml.safe_dump({"format": 1, "works": {name: {"title": name, "status": "open", **fields}
                                                  for name, fields in records.items()}}, sort_keys=False)


def merged(base, ours, theirs, path="a/state/works.yaml", take="ours"):
    result = merge_texts(base, ours, theirs, path, take, known=[WorksKind.merging])
    return yaml.safe_load(result.text), {".".join(item.path): (item.ours, item.theirs) for item in result.conflicts}


def test_different_fields_and_records_are_combined():
    base = works(x={"now": "One", "updated": "2026-01-01"}, y={}, z={})
    ours = works(x={"now": "Two", "updated": "2026-01-02"}, y={}, z={}, mine={})
    theirs = works(x={"now": "One", "question": "Why?", "updated": "2026-01-03"}, z={}, their={})
    data, conflicts = merged(base, ours, theirs)
    assert conflicts == {}
    assert list(data["works"]) == ["x", "z", "mine", "their"]
    assert data["works"]["x"] == {"title": "x", "status": "open", "question": "Why?", "now": "Two",
                                  "updated": "2026-01-03"}


@pytest.mark.parametrize(("take", "now"), [("ours", "Two"), ("theirs", "Three")])
def test_the_same_field_is_a_conflict(take, now):
    data, conflicts = merged(works(x={"now": "One", "open": ["a"]}), works(x={"now": "Two", "open": ["a", "b"]}),
                             works(x={"now": "Three", "open": ["a", "c"]}), take=take)
    assert conflicts == {"works.x.now": ("Two", "Three")}
    assert data["works"]["x"]["now"] == now and data["works"]["x"]["open"] == ["a", "b", "c"]
    assert merged(works(x={"now": "One"}), works(x={"now": "Two"}), works(x={"now": "Two"}))[1] == {}


def test_a_changed_and_removed_record_is_a_conflict():
    base, changed, removed = works(x={}), works(x={"now": "Busy"}), works()
    data, conflicts = merged(base, removed, changed)
    assert list(conflicts) == ["works.x"] and data["works"] == {}
    data, conflicts = merged(base, changed, removed)
    assert list(conflicts) == ["works.x"] and data["works"]["x"]["now"] == "Busy"
    assert merged(base, base, removed) == ({"format": 1, "works": {}}, {})


def test_lists_and_traces_merge_when_one_side_emptied_them():
    base = works(x={"open": ["a"], "done": {"k": "K"}})
    data, conflicts = merged(base, works(x={}), works(x={"open": ["a", "b"], "done": {"k": "K", "l": "L"}}))
    assert conflicts == {} and data["works"]["x"] == {"title": "x", "status": "open", "open": ["b"], "done": {"l": "L"}}
    data, _ = merged(works(x={"open": ["a", "b", "c"]}), works(x={"open": ["c", "b"]}),
                     works(x={"open": ["a", "c", "d"]}))
    assert data["works"]["x"]["open"] == ["c", "d"]


def test_the_queue_order_follows_the_side_that_changed_it():
    base, moved = works(a={}, b={}, c={}), works(c={}, a={}, b={})
    added = works(a={}, b={}, new={}, c={})
    assert list(merged(base, moved, added)[0]["works"]) == ["c", "a", "b", "new"]
    assert list(merged(base, added, moved)[0]["works"]) == ["c", "a", "b", "new"]
    assert list(merged(base, moved, works(b={}, a={}, c={}))[0]["works"]) == ["c", "a", "b"]


def test_archives_grow_on_both_sides():
    def closed(**records):
        return works(**{name: {"status": "done", "outcome": outcome, "closed": day}
                        for name, (outcome, day) in records.items()})

    data, conflicts = merged(closed(a=("A", "1")), closed(a=("A", "1"), b=("B", "2")),
                             closed(a=("A", "1"), c=("C", "2")), "a/archive/works.yaml")
    assert conflicts == {} and list(data["works"]) == ["a", "b", "c"]
    data, conflicts = merged("", closed(b=("B", "2")), closed(b=("Other", "3")))
    assert conflicts == {"works.b.outcome": ("B", "Other")} and data["works"]["b"]["closed"] == "3"


def entry(note_id, digest="a", edition=1, **fields):
    return {"id": note_id, "type": "note", "edition": edition, "digest": DIGESTS[digest], **fields}


def a_map(files, folders=None, **rest):
    return yaml.safe_dump({"format": 1, "folders": folders or {}, "files": files, **rest}, sort_keys=False)


def merged_map(base, ours, theirs, take="ours"):
    return merged(base, ours, theirs, "a/map.yaml", take)


def test_maps_merge_by_note_even_when_a_file_moved():
    base = a_map({"x.md": entry("x", links={"about": ["y"]}), "y.md": entry("y")}, {"d": {"about": "D"}})
    ours = a_map({"d/x.md": entry("x", links={"about": ["y", "z"]}), "y.md": entry("y"), "n.md": entry("n")},
                 {"d": {"about": "D"}, "e": {"about": "E"}}, ignore=["*.log"])
    theirs = a_map({"x.md": entry("x", "b", 2, about="Changed", links={"requires": ["y"]})}, {"d": {"about": "Dd"}})
    data, conflicts = merged_map(base, ours, theirs)
    assert conflicts == {}
    assert data["files"] == {
        "d/x.md": {"id": "x", "type": "note", "about": "Changed", "links": {"about": ["z"], "requires": ["y"]},
                   "edition": 2, "digest": DIGESTS["b"]},
        "n.md": entry("n")}
    assert data["folders"] == {"d": {"about": "Dd"}, "e": {"about": "E"}} and data["ignore"] == ["*.log"]


def test_editions_of_a_note_changed_on_both_sides_need_no_decision():
    base = a_map({"x.md": entry("x")})
    ours, theirs = a_map({"x.md": entry("x", "b", 2)}), a_map({"x.md": entry("x", "c", 3)})
    assert merged_map(base, ours, theirs) == merged_map(base, theirs, ours) == (yaml.safe_load(theirs), {})


def test_conflicts_in_maps():
    base = a_map({"x.md": entry("x", on_change="notify")})
    ours = a_map({"x.md": entry("x", on_change={"hint": "Look"})})
    theirs = a_map({"x.md": entry("x", on_change={"operation": "go"})})
    data, conflicts = merged_map(base, ours, theirs)
    assert conflicts == {"files.x.on_change": ({"hint": "Look"}, {"operation": "go"})}
    assert data["files"]["x.md"]["on_change"] == {"hint": "Look"}
    # The same new file under two ids, and two new files under the same id.
    ours, theirs = a_map({"n.md": entry("one")}), a_map({"n.md": entry("two")})
    for take, kept in (("ours", "one"), ("theirs", "two")):
        data, conflicts = merged_map(a_map({}), ours, theirs, take)
        assert conflicts == {"files.n.md.id": ("one", "two")} and data["files"]["n.md"]["id"] == kept
    data, conflicts = merged_map(a_map({}), a_map({"p/n.md": entry("n")}), a_map({"q/n.md": entry("n")}))
    assert conflicts == {"files.n.path": ("p/n.md", "q/n.md")} and list(data["files"]) == ["p/n.md"]


def test_other_parts_merge_by_key():
    data, conflicts = merged("a: {v: 1, t: [x]}\n", "a: {v: 2, t: [x]}\nb: {v: 1}\n", "a: {v: 1, t: [x, y]}\n",
                             "a/state/queue.yaml")
    assert (data, conflicts) == ({"a": {"v": 2, "t": ["x", "y"]}, "b": {"v": 1}}, {})
    data, conflicts = merged("p: {q: {r: 1}}\n", "p: {q: {r: 2}}\n", "p: {q: {r: 3}, s: 1}\n", "a/state/plan.yaml")
    assert data == {"p": {"q": {"r": 2}, "s": 1}} and conflicts == {"p.q.r": (2, 3)}
    assert merged("", "", "", "a/state/plan.yaml") == ({}, {})


def test_unreadable_versions_are_refused():
    for ours, path in (("format: [", "a/state/works.yaml"), ("format: 1\nworks: {x: y}\n", "a/state/works.yaml"),
                        ("format: 9\n", "a/map.yaml"), ("- x\n", "x.yaml")):
        with pytest.raises(KernelError):
            merge_texts("", ours, "", path, known=[WorksKind.merging])


def test_the_merge_itself_keeps_versions_untouched():
    base, ours, theirs = {"a": {"l": [1]}}, {"a": {"l": [1, 2]}}, {"a": {"l": [1, 3]}}
    assert Merge().run(base, ours, theirs) == {"a": {"l": [1, 2, 3]}}
    assert (base, ours, theirs) == ({"a": {"l": [1]}}, {"a": {"l": [1, 2]}}, {"a": {"l": [1, 3]}})
