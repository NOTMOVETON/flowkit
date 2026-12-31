import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.storage.map import InstanceMap, default_id, parse_map
from flowkit.kernel.storage.refs import Ref, parse_ref
from flowkit.kernel.storage.scan import Ignore

DIGEST = "sha256:" + "0" * 64


def entry(**changes):
    return {"id": "x", "edition": 1, "digest": DIGEST, **changes}


def test_the_documented_form_survives_a_round_trip():
    data = {"format": 1, "ignore": ["build/**"], "folders": {"d": {"about": "Decisions", "on_change": "notify"}},
            "files": {"d/x.md": entry(type="decision", about="Why", links={"based_on": ["research:dds@2"]},
                                      on_change={"hint": "Look"})}}
    content = parse_map(data, "map.yaml")
    assert content.render() == (
        "format: 1\nignore:\n- build/**\nfolders:\n  d:\n    about: Decisions\n    on_change: notify\nfiles:\n"
        "  d/x.md:\n    id: x\n    type: decision\n    about: Why\n    links:\n      based_on:\n"
        f"      - research:dds@2\n    edition: 1\n    digest: {DIGEST}\n    on_change:\n      hint: Look\n")
    assert parse_map(content.as_dict(), "map.yaml") == content


def test_defaults_and_omitted_values():
    content = parse_map({"format": 1, "files": {"x.md": entry(links={"about": []})}}, "map.yaml")
    assert content.files["x.md"].type == "note" and not content.files["x.md"].links
    assert "links" not in content.render() and "ignore" not in content.render()


@pytest.mark.parametrize("data", [
    {}, {"format": 2}, {"format": 1, "extra": 1}, {"format": 1, "files": {"../x": entry()}},
    {"format": 1, "files": {"a//x": entry()}}, {"format": 1, "files": {"x": {"id": "x"}}},
    {"format": 1, "files": {"x": entry(edition=0)}}, {"format": 1, "files": {"x": entry(edition=True)}},
    {"format": 1, "files": {"x": entry(digest="md5:1")}}, {"format": 1, "files": {"x": entry(id="-x")}},
    {"format": 1, "files": {"x": entry(), "y": entry()}}, {"format": 1, "files": {"x": entry(on_change="run")}},
    {"format": 1, "files": {"x": entry(links={"about": ["a b"]})}}, {"format": 1, "folders": {".": {"about": "x"}}},
])
def test_invalid_maps(data):
    with pytest.raises(KernelError) as caught:
        parse_map(data, "a/map.yaml")
    assert caught.value.code == "invalid_map" and "a/map.yaml" in caught.value.message


def test_changes_return_new_maps():
    empty = InstanceMap()
    content = parse_map({"format": 1, "files": {"x.md": entry()}}, "map.yaml")
    moved = content.with_file("d/x.md", content.files["x.md"], moved_from="x.md")
    assert list(moved.files) == ["d/x.md"] and list(content.files) == ["x.md"] and not empty.files
    assert moved.locate("x") == moved.locate("d/x.md") == moved.locate("./d/x.md") == "d/x.md"


@pytest.mark.parametrize("path, taken, expected", [
    ("d/Latency Budget.md", (), "latency-budget"),
    ("Обзор DDS (черновик).md", (), "обзор-dds-черновик"),
    ("й.md", (), "й"),  # decomposed letters are composed
    ("notes/readme.md", ("readme", "readme-2"), "readme-3"),
    ("+++.md", (), "note"),
    ("LICENSE", (), "license"),
    ("x" * 100 + ".md", ("x" * 80,), "x" * 78 + "-2"),
])
def test_default_ids(path, taken, expected):
    assert default_id(path, taken) == expected


def test_references():
    assert parse_ref("x") == Ref("x")
    assert parse_ref("робот.arm:обзор-dds@3") == Ref("обзор-dds", "робот.arm", 3)
    assert str(parse_ref("a.b:x@3")) == "a.b:x@3"
    assert str(parse_ref("a:x").seen_from("a")) == "x"
    for text in ("", "x@", "x@0", "x@01", ":x", "a..b:x", "a b", "a:b:c", "x@1.0", None):
        with pytest.raises(KernelError, match="Expected"):
            parse_ref(text)


def test_ignore_globs():
    rules = Ignore(["build/**", "*.log", "docs/*.tmp", "a/**/b?.md", "out/"])
    assert all(map(rules.file, ("build/x", "build/x/y.md", "x.log", "d/x.log", "docs/x.tmp", "a/b1.md", "a/c/d/b2.md",
                                "out/x")))
    assert not any(map(rules.file, ("rebuild/x", "docs/d/x.tmp", "a/b12.md", "x/out/y", "xalog")))
    assert rules.folder("build") and rules.folder("out") and not rules.folder("docs")
