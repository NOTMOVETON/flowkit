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
