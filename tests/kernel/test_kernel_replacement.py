"""Every replaceable part gives way to another one, without a change in any other area."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Sequence

import pytest
import yaml

from flowkit.kernel import api
from flowkit.kernel.errors import KernelError
from flowkit.kernel.extensions.sources import Fetched
from flowkit.kernel.extensions.state_parts import PartForm
from flowkit.kernel.search.api import Request, SearchContext
from flowkit.kernel.state.api import Kind, Listed, MergeForm, Part, StateService, Update
from flowkit.kernel.state.works import WorksKind
from flowkit.kernel.storage.api import Change, StorageService


class Changed:
    """Runs commands in the project of a workspace with a kernel that ``setup`` has changed."""

    def __init__(self, workspace, setup: Callable[[api.Kernel], None]) -> None:
        self.root = workspace.root
        self.write = workspace.write
        self._setup = setup

    def call(self, command: str, **args: Any) -> dict[str, Any]:
        return api.dispatch(command, args, session="s1", human=True, root=self.root, setup=self._setup)

    def ok(self, command: str, **args: Any) -> dict[str, Any]:
        result = self.call(command, **args)
        assert result["ok"], result
        return result

    def fails(self, command: str, code: str, **args: Any) -> None:
        result = self.call(command, **args)
        assert not result["ok"] and result["error"]["code"] == code, result


@pytest.fixture
def one(sample):
    """A project with the sample instance ``a``."""
    sample.ok("connect", extension="sample", folder="a")
    return sample


# Storage.


class RecordingStorage:
    """Another storage: it answers with the help of the default one and writes down what it was asked."""

    def __init__(self, inner: StorageService, calls: list[str]) -> None:
        self._inner = inner
        self._calls = calls

    def __getattr__(self, name: str) -> Any:
        self._calls.append(name)
        return getattr(self._inner, name)


def test_everything_that_concerns_notes_goes_through_the_storage_service(one):
    calls: list[str] = []

    def setup(kernel: api.Kernel) -> None:
        default = kernel.services.storage
        kernel.services.storage = lambda project, **parts: RecordingStorage(default(project, **parts), calls)

    project = Changed(one, setup)

    def used(command: str, **args: Any) -> set[str]:
        calls.clear()
        project.ok(command, **args)
        return set(calls)

    for name in ("x", "y"):
        project.write(f"a/{name}.md", f"Text about {name}\n")
        assert {"register", "describe_registered", "publish"} <= used("register", instance="a", paths=[f"{name}.md"])
    assert "link" in used("link", instance="a", note="x", relation="about", targets=["y"])
    assert "resolve" in used("set", instance="a", target="works.w", changes=["title=Work", "materials+=x"])
    assert "pin" in used("set", instance="a", target="works.w", changes=["status=done", "outcome=Written"])
    assert "maps" in used("search", instance="a", query="text")
    assert "maps" in used("open", address="a")
    assert "problems" in used("problems")
    assert "follow" in used("check", instance="a")


# Search.


class PlainSearch:
    """Finds texts that contain the query, without any index."""

    def __init__(self, root: Path, context: Callable[[], SearchContext], followed: list[tuple[str, str]]) -> None:
        self._context = context
        self._followed = followed

    def search(self, storage: StorageService, request: Request) -> dict[str, Any]:
        found = []
        for source in self._context().parts.sources.values():
            if source.archive and not request.archive:
                continue
            for address, versions in source.listing(storage).items():
                documents = [source.load(storage, address, name) for name in versions]
                found += [f"{address}:{item.key.id}" for item in documents
                          if item is not None and item.text and request.text in item.text]
        return {"results": [{"ref": ref} for ref in found]}

    def follow(self, changes: Sequence[Change]) -> None:
        self._followed += [(change.event, change.entry.id) for change in changes]

    def status(self, storage: StorageService) -> dict[str, Any]:
        return {"outdated": 0}

    def update(self, storage: StorageService, *, rebuild: bool = False, seconds: float | None = None) -> dict[str, Any]:
        return {"rebuilt": rebuild}


def test_another_search_answers_follows_changes_and_reads_closed_works(one):
    followed: list[tuple[str, str]] = []

    def setup(kernel: api.Kernel) -> None:
        kernel.services.search = lambda root, context: PlainSearch(root, context, followed)

    project = Changed(one, setup)
    project.write("a/x.md", "A rare bird\n")
    project.ok("register", instance="a", paths=["x.md"])
    assert followed == [("new", "x")]
    project.ok("set", instance="a", target="works.w", changes=["title=Look for a rare bird"])
    project.ok("set", instance="a", target="works.w", changes=["status=done", "outcome=Seen"])

    def find(**args: Any) -> list[str]:
        return [item["ref"] for item in project.ok("search", instance="a", query="rare bird", **args)["results"]]

    assert find() == ["a:x"]
    assert find(archive=True) == ["a:x", "a:works.w"]
    assert project.ok("index")["outdated"] == 0
    assert project.ok("index", action="rebuild")["rebuilt"] is True
    assert not (one.root / ".flowkit/index").exists()


# State.


class RecordingState(RecordingStorage):
    """Another state service, built like the other storage."""


def test_everything_that_concerns_state_goes_through_the_state_service(one):
    calls: list[str] = []

    def setup(kernel: api.Kernel) -> None:
        default = kernel.services.state
        kernel.services.state = lambda storage, **parts: RecordingState(default(storage, **parts), calls)

    project = Changed(one, setup)
    for command, args, expected in (
            ("set", {"instance": "a", "target": "works.w", "changes": ["title=Work"]}, "update"),
            ("state", {"instance": "a"}, "read"), ("open", {"address": "a"}, "read"),
            ("open", {"address": "a.check", "work": "w"}, "begin")):
        calls.clear()
        project.ok(command, **args)
        assert expected in calls, command


class TallyKind(Kind):
    """A state part that counts: every field is a whole number and never gets smaller."""

    def dump(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        return dict(sorted(content.items()))

    def validate(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        for name, value in content.items():
            if not isinstance(value, int):
                raise KernelError("invalid_value", f"{name} must be a whole number.", field=name)
        return content

    def commit(self, state: StateService, part: Part, update: Update) -> dict[str, Any]:
        after = self.validate(part, update.after)
        smaller = [name for name, value in (update.before or {}).items() if after.get(name, 0) < value]
        if smaller:
            raise KernelError("invalid_value", f"{smaller[0]} cannot get smaller.", field=smaller[0])
        state.write(part, after)
        return {"total": sum(after.values())}


def test_a_new_kind_of_state_works_from_the_manifest_to_the_command(project, make_extension):
    source = make_extension(state={"votes": {"kind": "tally"}},
                            assemblies={"order": {"state_fields": ["votes.yes"]}, "method": "instructions/method.md"})
    refused = project.fails("install", "invalid_manifest", source=str(source))
    assert "works, records, document" in refused["message"]

    def setup(kernel: api.Kernel) -> None:
        kernel.state_kinds["tally"] = TallyKind()

    changed = Changed(project, setup)
    assert changed.ok("validate", folder=str(source))["state"] == ["votes"]
    changed.ok("install", source=str(source))
    changed.ok("connect", extension="sample", folder="a")
    assert changed.ok("set", instance="a", target="votes", changes=["yes=2", "no=1"])["total"] == 3
    assert changed.ok("state", instance="a")["state"] == {"votes": {"no": 1, "yes": 2}}
    assert project.read("a/state/votes.yaml").index("no") < project.read("a/state/votes.yaml").index("yes")
    changed.fails("set", "invalid_value", instance="a", target="votes", changes=["yes=1"])
    changed.fails("set", "invalid_value", instance="a", target="votes", changes=["yes=many"])
    assert "yes: 2" in changed.ok("open", address="a")["text"]


class TicketsKind(WorksKind):
    """Works that no extension includes: each declares its own part and may add fields."""

    form = PartForm(described=True)


class LoansKind(Kind):
    """Records that can be removed, refer to notes, are listed in entries and count how often they were renewed."""

    form = PartForm(contract="terms")
    record = "loan"
    removable = True
    listed = True
    references = ("covers",)
    merging = MergeForm(rules={"renewed": lambda name, ours, theirs: ours[name] + theirs[name]})

    def validate(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        return content

    def commit(self, state: StateService, part: Part, update: Update) -> dict[str, Any]:
        content = state.read(part)
        if update.after:
            state.write(part, {**content, update.record: update.after})
            return {}
        state.write(part, {name: fields for name, fields in content.items() if name != update.record})
        return {"status": "removed"}

    def overview(self, content: dict[str, Any]) -> list[Listed]:
        return [Listed(name, fields, active="due" in fields) for name, fields in sorted(content.items())]


def _with_kinds(kernel: api.Kernel) -> None:
    kernel.state_kinds.update(tickets=TicketsKind(), loans=LoansKind())


@pytest.fixture
def desk(project, make_extension):
    """A project whose instance has a part of a works-like and one of a records-like kind from outside."""
    source = make_extension(
        state={"works": "core.works", "tickets": {"kind": "tickets", "fields": {"room": "Where it is"}},
               "loans": {"kind": "loans", "terms": "contracts/loans.yaml"}},
        files={"contracts/loans.yaml": "properties: {}\n"},
        assemblies={"order": {"text": "Order"}, "method": "instructions/method.md"})
    changed = Changed(project, _with_kinds)
    changed.ok("install", source=str(source))
    changed.ok("connect", extension="sample", folder="a")
    project.write("a/book.md", "Pages about tides\n")
    changed.ok("register", instance="a", paths=["book.md"])
    return changed


def _give_the_book_away(desk: Changed) -> None:
    desk.ok("connect", extension="sample", folder="b")
    (desk.root / "a/book.md").rename(desk.root / "b/book.md")
    desk.ok("register", instance="b", paths=["book.md"], moved_from="a:book")


def test_a_works_like_kind_from_outside_does_all_that_works_do(desk):
    def change(target: str, *changes: str, **args: Any) -> dict[str, Any]:
        return desk.ok("set", instance="a", target=target, changes=list(changes), **args)

    change("tickets.leak", "title=Stop the leak", "room=Cellar", "materials+=book")
    change("tickets.paint", "title=Paint it", "after+=leak")
    assert desk.ok("move", instance="a", target="tickets.paint", place="before", other="leak")["order"] == [
        "paint", "leak"]
    assert "Stop the leak" in desk.ok("open", address="a.check", work="leak")["text"]
    assert "leak" in desk.ok("open")["text"]
    other = api.dispatch("state", {"instance": "a"}, session="s2", root=desk.root, setup=_with_kinds)
    assert other["open_in_another_session"] == ["tickets.paint", "tickets.leak"]
    assert desk.call("forget", instance="a", note="book")["error"]["code"] == "note_in_use"
    # Works of the same name in both parts do not touch each other.
    change("works.leak", "title=Another leak")
    closed = change("tickets.leak", "status=done", "outcome=The valve was old")
    assert closed["file"].endswith("a/archive/tickets.yaml") and closed["fields"]["materials"] == ["book@1"]
    assert desk.ok("state", instance="a", target="works.leak")["state"]["works.leak"]["title"] == "Another leak"
    assert desk.ok("state", instance="a", target="tickets.leak")["state"]["tickets.leak"]["status"] == "done"
    found = desk.ok("search", instance="a", query="valve", archive=True)["results"]
    assert [item["ref"] for item in found] == ["tickets.leak"]
    _give_the_book_away(desk)
    assert desk.ok("reopen", instance="a", target="tickets.leak")["fields"]["materials"] == ["b:book"]
    desk.fails("set", "invalid_request", instance="a", target="tickets.leak", remove=True)


def test_a_records_like_kind_from_outside_is_removed_listed_referred_to_and_merged(desk, monkeypatch):
    desk.ok("set", instance="a", target="loans.atlas", changes=["title=Atlas", "due=2027-01-02", "covers+=book"])
    desk.ok("set", instance="a", target="loans.bird", changes=["title=Bird"])
    entry = desk.ok("open", address="a")["text"]
    assert "## Loans" in entry and entry.index("`atlas` — Atlas") < entry.index("`bird` — Bird")
    assert "`a` · `atlas` — Atlas" in desk.ok("open")["text"]
    assert desk.ok("state", instance="a", target="loans", limit=1)["counts"] == {"loans": 2}
    assert "loan a: atlas" in str(desk.call("forget", instance="a", note="book")["error"])
    _give_the_book_away(desk)
    assert desk.ok("state", instance="a", target="loans.atlas")["state"]["loans.atlas"]["covers"] == ["b:book"]
    desk.fails("reopen", "invalid_request", instance="a", target="loans.atlas")
    for name, count in (("base", 1), ("ours", 2), ("theirs", 5)):
        desk.write(f"{name}.yaml", f"bird: {{title: Bird, renewed: {count}}}\n")
    monkeypatch.chdir(desk.root)
    desk.ok("merge-file", base="base.yaml", ours="ours.yaml", theirs="theirs.yaml", path="a/state/loans.yaml")
    assert yaml.safe_load((desk.root / "ours.yaml").read_text()) == {"bird": {"title": "Bird", "renewed": 7}}
    assert desk.ok("set", instance="a", target="loans.bird", remove=True)["status"] == "removed"


# Extension sources.


class ShelfSource:
    """``shelf:<name>``: a folder on a shelf that only this kind knows."""

    name = "shelf"

    def __init__(self, shelf: Path) -> None:
        self._shelf = shelf

    def accepts(self, source: str) -> bool:
        return source.startswith("shelf:")

    @contextmanager
    def fetch(self, source: str, base: Path, extension_id: str | None):
        yield Fetched(self._shelf / source.partition(":")[2], source)


def test_a_new_kind_of_source_installs_and_restores_extensions(project, make_extension, user):
    folder = make_extension()
    assert not project.call("install", source=f"shelf:{folder.name}")["ok"]

    def setup(kernel: api.Kernel) -> None:
        kernel.sources.register(ShelfSource(folder.parent))

    changed = Changed(project, setup)
    changed.ok("install", source=f"shelf:{folder.name}")
    changed.ok("connect", extension="sample", folder="a")
    assert project.yaml("flowkit.yaml")["extensions"]["sample"]["source"] == f"shelf:{folder.name}"
    # Another computer has the project but not the extension.
    user.extensions.rename(user.extensions.with_name("elsewhere"))
    assert project.status()["broken"]
    changed.ok("sync")
    assert project.addresses() == {"a": "a"}


def test_a_part_registered_for_one_kernel_does_not_reach_another(user):
    changed = api.Kernel(None, user, setup=lambda kernel: kernel.state_kinds.update(tally=TallyKind()))
    changed.services.search = PlainSearch
    changed.sources.register(ShelfSource(Path()))
    other = api.Kernel(None, user)
    assert "tally" not in other.state_kinds and other.services.search is not PlainSearch
    assert "shelf" not in [kind.name for kind in other.sources.kinds]
