import pytest

from flowkit.kernel.errors import KernelError
from flowkit.kernel.io import yaml

COMMENTED = """\
# Project of the owner
format: 2   # do not change

instances:
  - robotics      # main work
  # the arm lives inside
  - {path: robotics/arm, name: arm}
description: "Quoted: text"
"""


@pytest.mark.parametrize("text", [
    "a: 1\na: 2", "1: a", "<<: {a: 1}", "a: !!python/none x", "a: .nan", "a: &x [*x]", "a: [", "[1]", "",
])
def test_load_rejects_what_is_outside_the_dialect(text):
    with pytest.raises(KernelError) as caught:
        yaml.load(text)
    assert caught.value.code == "invalid_yaml"


def test_load_limits_depth():
    with pytest.raises(KernelError):
        yaml.load("a: " + "[" * 120 + "]" * 120)


def test_load_keeps_ambiguous_words_and_dates_as_text():
    assert yaml.load("a: yes\nb: 2026-12-30\nc: 010\nd: 1.0.0") == {
        "a": "yes", "b": "2026-12-30", "c": "010", "d": "1.0.0"}


def test_dump_is_canonical_and_reads_back():
    value = {"b": {"list": ["1", "true", {"k": None}]}, "a": "длинный " * 40, "n": 1.5, "empty": {}}
    text = yaml.dump(value)
    assert yaml.load(text) == value
    assert text.startswith("b:\n  list:\n  - '1'\n  - 'true'\n") and text.endswith("\n")
    assert len(text.splitlines()) == 8  # long text is not wrapped


def test_edit_keeps_comments_quotes_and_indentation():
    result = yaml.edit(COMMENTED, lambda data: data["instances"].append("research"))
    assert result == COMMENTED.replace("name: arm}\n", "name: arm}\n  - research\n")


@pytest.mark.parametrize("text", [
    "a:\n- x\n- y\nb:\n    c: 1\n", "a:\n    - x\nb:\n  c:\n    d: 2026-12-30\n", "a: [1, 2]  # flow\nb: 0x1F\n",
    "a: >\n  folded text\n  here\nb: |\n  literal\n", "a: 1e3\nb: 1.50\nc: yes\n",
])
def test_edit_changes_nothing_else(text):
    def change(data):
        data["new"] = "value"
    assert yaml.edit(text, change) == text + "new: value\n"


def test_edit_refuses_to_change_a_shared_alias():
    with pytest.raises(KernelError) as caught:
        yaml.edit("a: &x {k: 1}\nb: *x\n", lambda data: data["a"].update(k=2))
    assert caught.value.code == "edit_failed"


LIST = """\
items:
  # above one
  - one
  # below one

  - two     # about two
  # below two
  - {name: three}   # about three

# Meant for the next field.
next: 1
"""
MAPPING = """\
items:
  # above one
  one: 1
  # below one
  two:
    # inside two
    deep: 2   # about two

    # below two
  three: |
    text
    # Heading, no comment
# Meant for the next field.
next: 1
"""


@pytest.mark.parametrize(("place", "gone"), [
    (0, ["  - one\n"]), (1, ["  - two     # about two\n"]), (2, ["  - {name: three}   # about three\n"])])
def test_removing_an_item_keeps_the_comment_lines_around_it(place, gone):
    result = yaml.edit(LIST, lambda data: data["items"].__delitem__(place))
    assert result == "".join(line for line in LIST.splitlines(keepends=True) if line not in gone)


@pytest.mark.parametrize(("name", "gone"), [
    ("one", ["  one: 1\n"]), ("two", ["  two:\n", "    # inside two\n", "    deep: 2   # about two\n"]),
    ("three", ["  three: |\n", "    text\n", "    # Heading, no comment\n"])])
def test_removing_a_field_keeps_the_comment_lines_around_it(name, gone):
    result = yaml.edit(MAPPING, lambda data: data["items"].__delitem__(name))
    assert result == "".join(line for line in MAPPING.splitlines(keepends=True) if line not in gone)


@pytest.mark.parametrize("text", [LIST, MAPPING])
def test_the_next_field_keeps_its_comment_when_everything_above_goes(text):
    result = yaml.edit(text, lambda data: data.__delitem__("items"))
    assert result.lstrip() == "# Meant for the next field.\nnext: 1\n"


@pytest.mark.parametrize(("text", "field", "kept"), [
    ("search: {semantic: off}\n# about it\nsettings:\n  depth: deep\n", "settings", "# about it\n"),
    ("a: {b: 1}\n# about it\nc: 1\n", "c", "# about it\n"),
])
def test_a_comment_above_a_removed_field_stays(text, field, kept):
    assert kept in yaml.edit(text, lambda data: data.pop(field))


def test_a_comment_that_would_fall_into_a_text_does_not_stop_an_edit():
    text = "description: |\n  Notes.\nsettings:\n  depth: deep\n  # folder: sources\n"
    assert yaml.load(yaml.edit(text, lambda data: data.pop("settings"))) == {"description": "Notes.\n"}


def test_removing_the_last_field_keeps_the_comment_at_the_end():
    assert yaml.edit("a: 1\nb: 2\n# The end.\n", lambda data: data.pop("b")) == "a: 1\n# The end.\n"


def test_replace_string_preserves_unrelated_bytes():
    text = 'description: 0.1.0\r\n"version": "0.1.0"    # release\r\n'
    assert yaml.replace_string(text, "version", "1.20.30") == text.replace('"0.1.0"', '"1.20.30"')
    assert yaml.load(yaml.replace_string("v: plain\n", "v", "true")) == {"v": "true"}
