"""Three kinds of inputs: of the caller, of FlowKit and settings."""

import pytest
import yaml
from kernel_contexts import STUDY, STUDY_FILES, ordered

from flowkit.kernel.context.inputs import resolve_brief
from flowkit.kernel.errors import KernelError
from flowkit.kernel.schema import parse_contract

CONTRACT = """\
required: [question, code]
properties: {question: What, scope: Limits, depth: {enum: [quick, normal, deep]}, code: Where}
system: {code: caller.project.code, mode: call.mode}
settings: {depth: normal}
"""
SYSTEM = {"caller.project.code": "/src", "call.mode": "agent"}


def resolve(inputs, *, system=SYSTEM, settings=None, required=()):
    contract = parse_contract(yaml.safe_load(CONTRACT), CONTRACT)
    return resolve_brief(contract, inputs, system=system, settings=settings or {}, required=required)


def code_of(inputs, **options):
    with pytest.raises(KernelError) as caught:
        resolve(inputs, **options)
    return caught.value.code


def test_every_value_has_an_origin():
    brief = resolve({"question": "Why?"})
    assert brief.values == {"question": "Why?", "code": "/src", "mode": "agent", "depth": "normal"}
    assert brief.origins == {"question": "caller", "code": "system", "mode": "system", "depth": "default"}
    assert brief.of("system") == {"code": "/src", "mode": "agent"}


def test_setting_precedence():
    assert resolve({"question": "x"}, settings={"depth": "deep"}).of("instance") == {"depth": "deep"}
    brief = resolve({"question": "x", "depth": "quick"}, settings={"depth": "deep"})
    assert (brief.values["depth"], brief.origins["depth"]) == ("quick", "caller")
    # A setting of another skill does not appear here.
    assert "other" not in resolve({"question": "x"}, settings={"other": 1}).values


def test_refused_values():
    assert code_of({"question": "x", "mode": "human"}) == "system_input"
    assert code_of({}) == "schema_validation"
    assert code_of({"question": "x", "extra": 1}) == "schema_validation"
    assert code_of({"question": "x", "depth": "abyssal"}) == "schema_validation"
    assert code_of({"question": "x"}, settings={"depth": "abyssal"}) == "schema_validation"
    assert code_of({"question": "x"}, required=["scope"]) == "schema_validation"
    # The caller cannot supply a system value, so its absence is a problem of the project.
    assert code_of({"question": "x"}, system={"call.mode": "agent"}) == "missing_system_value"


def test_a_preview_names_what_is_missing():
    brief = resolve(None, system={"call.mode": "human"}, required=["scope"])
    assert brief.values == {"mode": "human", "depth": "normal"}
    assert brief.missing == ("question", "code", "scope")
    with pytest.raises(KernelError):
        resolve_brief(parse_contract(yaml.safe_load(CONTRACT), CONTRACT), {"mode": "x"}, system={}, settings={})


def test_the_delivered_brief_shows_origins(lab):
    text = lab.text("research.investigate", inputs={"question": "Why?"})
    ordered(text, "From the caller:", "question: Why?", "Filled by FlowKit:", f"folder: {lab.root}/research",
            "mode: human", "Default settings of the extension:", "depth: normal", "do not pass: `folder`")
    assert "code: /" not in text
    lab.ok("settings", address="research", name="depth", value="deep")
    ordered(lab.text("research.investigate", inputs={"question": "Why?"}), "Settings of the instance:", "depth: deep")
    text = lab.text("research.investigate", inputs={"question": "Why?", "depth": "quick"})
    ordered(text, "From the caller:", "depth: quick", "Filled by FlowKit:")
    assert "Settings of the instance:" not in text
    text = lab.text("research.investigate")
    assert "Required and not supplied yet: `question`." in text


def test_refusals_reach_the_agent(lab):
    lab.fails("open", "system_input", address="research.investigate", inputs={"question": "x", "folder": "/"})
    lab.fails("open", "schema_validation", address="research.investigate", inputs={})
    lab.fails("open", "invalid_request", address="research", inputs={})
    lab.fails("open", "invalid_request", inputs={})


def test_caller_values_come_from_the_instance_that_calls(lab):
    text = lab.text("code.architecture.research", inputs={"question": "x"})
    assert f"code: {lab.root}/src" in text
    text = lab.text("research.investigate", **{"from": "code"}, inputs={"question": "x"})
    ordered(text, f"code: {lab.root}/src", "mode: agent")


def test_references_in_inputs_must_name_notes(bare, make_method):
    contract = ("required: []\nproperties:\n  basis: {type: string, format: reference}\n"
                "  more: {type: array, items: {type: string, format: reference}}\n  free: Anything\n")
    manifest = {**STUDY, "skills": {"check": {**STUDY["skills"]["check"], "inputs": "refs.yaml"}}}
    bare.ok("install", source=str(make_method(manifest, {**STUDY_FILES, "refs.yaml": contract})))
    bare.write("flowkit.yaml", "format: 2\nextensions: {study: {version: 1.0.0}}\ninstances: [a, b]\n")
    bare.instance("a", extension="study")
    bare.instance("b", extension="study")
    bare.write("a/map.yaml", "format: 1\nfolders: {}\nfiles: {x.md: {id: latency, type: note, edition: 2, "
               f"digest: 'sha256:{'0' * 64}'}}}}\n")

    def check(skill="a.check", **inputs):
        return bare.call("open", address=skill, inputs=inputs)

    assert check(basis="latency", more=["latency@2", "a:latency@1"], free="nothing here")["ok"]
    assert check("b.check", basis="a:latency")["ok"]
    for skill, value, code in (("a.check", "none", "unknown_note"), ("a.check", "latency@3", "unknown_note"),
                               ("b.check", "latency", "unknown_note"), 
                               ("a.check", "two words", "invalid_note_reference"),
                               ("a.check", "none:latency", "unknown_instance")):
        assert check(skill, basis=value)["error"]["code"] == code, value
        assert check(skill, more=[value])["error"]["code"] == code
