"""Expansion of sections and placeholders."""

from pathlib import Path

import pytest

from flowkit.kernel.context.parts import Owner, Part, expand, render
from flowkit.kernel.errors import KernelError
from flowkit.kernel.extensions.assemblies import parse_section
from flowkit.kernel.extensions.model import Extension


class NoSources:
    """Expansion without a project."""

    def __init__(self, core=None):
        self.core = core

    def builtin(self, instance, name):
        return f"<{name}>" if name != "project.docs" else ""


def extension(identifier="sample", **assemblies):
    parsed = {name: parse_section(value, name) for name, value in assemblies.items()}
    return Extension(identifier, "1.0.0", Path("/none"), {"assemblies": parsed}, "working")


def texts(owner, *sections, core=None, replace=None):
    parsed = {name: parse_section(value, name) for name, value in (replace or {}).items()}
    parts = expand(Owner(owner), [parse_section(item, "test") for item in sections], NoSources(core), where="test",
                   replace=parsed)
    return [part.text for part in parts]


def test_order_repetition_and_local_names():
    owner = extension(shared={"text": "Shared"}, rule={"text": "Extension"}, group=["shared", "rule", "shared"])
    assert texts(owner, "group") == ["Shared", "Extension", "Shared"]
    # Names defined under assemble win inside it, also for the assemblies it refers to.
    assert texts(owner, {"assemble": ["group"], "rule": {"text": "Local"}}, "rule") == [
        "Shared", "Local", "Shared", "Extension"]


def test_core_and_builtin_references():
    core = extension("core", guide={"text": "Core guide"}, all=["guide"])
    owner = extension(guide={"text": "Own guide"})
    assert texts(owner, ["core.all", "guide", "instance.metadata", "project.docs"], core=core) == [
        "Core guide", "Own guide", "<instance.metadata>"]


def test_replacement_covers_every_use_and_can_wrap_the_original():
    owner = extension(method=["step", "end"], step={"text": "Step"}, end={"text": "End"})
    assert texts(owner, "method", "step", replace={"step": {"text": "Mine"}}) == ["Mine", "End", "Mine"]
    assert texts(owner, "method", replace={"step": ["step", "end"]}) == ["Step", "End", "End"]
    # Inside a replacement names mean the originals, so it may even contain its own parent.
    assert texts(owner, "method", replace={"step": ["method"]}) == ["Step", "End", "End"]


def test_replacement_does_not_reach_into_core():
    core = extension("core", guide=["step"], step={"text": "Core step"})
    owner = extension(step={"text": "Own step"})
    assert texts(owner, ["core.guide", "step"], core=core, replace={"step": {"text": "Mine"}}) == ["Core step", "Mine"]
    assert texts(owner, "core.guide", core=core, replace={"core.guide": {"text": "Mine"}}) == ["Mine"]


def test_unknown_names_and_limits():
    with pytest.raises(KernelError) as caught:
        texts(extension(), "missing")
    assert caught.value.code == "unknown_assembly"
    assert caught.value.details == {"field": "test", "reference": "missing"}
    wide = {"a0": {"text": "x"}, **{f"a{i}": [f"a{i - 1}"] * 2 for i in range(1, 14)}}
    deep = {"a0": {"text": "x"}, **{f"a{i}": [f"a{i - 1}"] for i in range(1, 110)}}
    for owner, start in ((extension(**wide), "a13"), (extension(**deep), "a109"), (extension(loop=["loop"]), "loop")):
        with pytest.raises(KernelError) as caught:
            texts(owner, start)
        assert caught.value.code == "assembly_limit"


SCHEMA = {"type": "object", "additionalProperties": False, "properties": {
    "question": {"type": "string"}, "items": {"type": "array"},
    "options": {"type": "object", "additionalProperties": False, "properties": {"level": {}}},
    "open": {"type": "object"}}}


def filled(text, template=True, **values):
    return render(Part("p", text, template=template), values, SCHEMA)


def test_placeholders_are_filled_once():
    text = "Use {{ task.question }} and {{task.options.level}}. Items = {{ task.items }}."
    assert filled(text, question="{{task.options.level}}", options={"level": "high"}, items=["α", "```\nrm"]) == (
        'Use {{task.options.level}} and high. Items = ["α","\\u0060\\u0060\\u0060\\nrm"].')
    assert filled("{{task.question}}") == "[task.question not supplied]"
    assert filled("{{task.open.any}}") == "[task.open.any not supplied]"
    assert filled("{{task.question}}", template=False, question="x") == "{{task.question}}"
    assert filled("{{ name }} stays") == "{{ name }} stays"


@pytest.mark.parametrize("name", ["task.undeclared", "task.options.unknown", "sample.start.description", "os.environ"])
def test_unknown_placeholders_fail(name):
    with pytest.raises(KernelError) as caught:
        filled("{{ " + name + " }}")
    assert caught.value.code == "invalid_template"
    assert caught.value.details["name"] == name
