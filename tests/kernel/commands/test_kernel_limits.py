"""Answers stay short however many notes there are."""

from __future__ import annotations

import json

import pytest

from flowkit.kernel import api

MANY = 300
_BYTES = 40_000


@pytest.fixture
def many(sample):
    """An instance with many registered notes that link to one of them."""
    sample.ok("connect", extension="sample", folder="a")
    sample.ok("connect", extension="sample", folder="b")
    for number in range(MANY):
        sample.write(f"a/n{number:03}.md", f"Note {number} [gone](gone.md)\n" if number % 2 else f"Note {number}\n")
    return sample


def size(result) -> int:
    return len(json.dumps(result))


def test_bulk_registration_is_summed_up(many):
    paths = [f"n{number:03}.md" for number in range(MANY)]
    done = many.ok("register", instance="a", paths=paths)
    assert done["summary"] == {"new": MANY} and len(done["notes"]) == 20 and done["total"] == MANY // 2
    assert all("broken_prose" in note for note in done["notes"]) and size(done) < _BYTES
    few = many.ok("register", instance="a", paths=paths[:3])
    assert "summary" not in few and len(few["notes"]) == 3
    for path in paths:
        many.write(f"a/{path}", "Other\n")
    accepted = many.ok("accept", instance="a", notes=paths)
    assert accepted["summary"] == {"accepted": MANY} and accepted["notes"] == []
    for path in paths:
        many.write(f"a/{path}", "Third\n")
    assert many.ok("revert", instance="a", notes=paths)["summary"] == {"reverted": MANY}


def test_lists_come_in_pages(many):
    [found] = many.ok("check", instance="a")["instances"]
    assert len(found["new"]) == 20 and found["counts"] == {"new": MANY}
    [rest] = many.ok("check", instance="a", limit=1000, offset=20)["instances"]
    assert sorted(found["new"] + rest["new"]) == [f"n{number:03}.md" for number in range(MANY)]
    assert len(many.ok("check")["instances"][0]["new"]) == 5
    paths = [f"n{number:03}.md" for number in range(MANY)]
    many.ok("register", instance="a", paths=paths)
    for number in range(1, 130):
        many.ok("link", instance="a", note=f"n{number:03}", relation="about", targets=["n000"])
    links = many.ok("links", instance="a", ref="n000")
    assert len(links["incoming"]) == 100 and links["counts"] == {"incoming": 129} and links["outgoing"] == []
    assert len(many.ok("links", instance="a", ref="n000", offset=100)["incoming"]) == 29
    [listed] = many.ok("problems", instance="a")["instances"]
    assert len(listed["broken_prose"]) == 20 and listed["counts"]["broken_prose"] == MANY // 2
    assert size(many.ok("problems")) < _BYTES
    error = many.fails("forget", "note_in_use", instance="a", note="n000")
    assert error["details"]["count"] == 129 and size(error) < 5_000
    shown = many.ok("map", instance="a", limit=2, offset=MANY - 1)
    assert len(shown["files"]) == 1 and shown["total"] == MANY


def test_a_page_of_the_state_is_what_the_session_has_seen(project, make_extension):
    project.ok("install", source=str(make_extension(state={"works": "core.works"})))
    project.ok("connect", extension="sample", folder="a")
    for number in range(4):
        project.ok("set", instance="a", target=f"works.w{number}", changes=[f"title=Work {number}"])

    def other(command, **args):
        return api.dispatch(command, {"instance": "a", **args}, session="s2", root=project.root)
    shown = other("state", limit=2)
    assert list(shown["state"]["works"]) == ["w0", "w1"] and shown["counts"] == {"works": 4}
    assert other("set", target="works.w1", changes=["title=New"])["ok"]
    assert other("set", target="works.w3", changes=["title=New"])["error"]["code"] == "field_changed"
    assert list(other("state", target="works", offset=3)["state"]["works"]) == ["w3"]
