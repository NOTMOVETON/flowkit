"""Every replaceable part gives way to another one, without a change in any other area."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable

import pytest

from flowkit.kernel import api
from flowkit.kernel.errors import KernelError
from flowkit.kernel.extensions.sources import Fetched
from flowkit.kernel.search.api import Request, SearchContext
from flowkit.kernel.state.api import Op, Part, StateService, Update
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

    def follow(self, change: Change) -> None:
        self._followed.append((change.event, change.entry.id))

    def status(self, storage: StorageService) -> dict[str, Any]:
        return {"outdated": 0}

    def update(self, storage: StorageService, *, rebuild: bool = False) -> dict[str, Any]:
        return {"rebuilt": rebuild}

    def fetch_model(self) -> dict[str, Any]:
        raise KernelError("invalid_request", "There is no model.")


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
    assert project.call("index", action="fetch-model")["error"]["message"] == "There is no model."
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


class TallyKind:
    """A state part that counts: every field is a whole number and never gets smaller."""

    contract = None
    nested = False

    def load(self, part: Part, data: dict[str, Any]) -> dict[str, Any]:
        return data

    def dump(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        return dict(sorted(content.items()))

    def validate(self, part: Part, content: dict[str, Any]) -> dict[str, Any]:
        for name, value in content.items():
            if not isinstance(value, int):
                raise KernelError("invalid_value", f"{name} must be a whole number.", field=name)
        return content

    def record_path(self, part: Part, record: str | None) -> tuple[str, ...]:
        return ()

    def prepare(self, part: Part, op: Op) -> Op:
        return op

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
