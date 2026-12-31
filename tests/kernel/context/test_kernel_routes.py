"""Addresses, routes between skills, one-off calls and visibility."""

import pytest
from kernel_contexts import DEMO, STUDY, STUDY_FILES, ordered

from flowkit.kernel.context.routing import Extensions, Router
from flowkit.kernel.errors import KernelError


@pytest.fixture
def router(lab):
    kernel = lab.kernel()
    project = kernel.project()
    return Router(project, Extensions(project, kernel.store, kernel.approvals))


def code_of(router, address, caller=None):
    with pytest.raises(KernelError) as caught:
        router.resolve(address, router.project.instance(caller) if caller else None)
    return caught.value.code


def test_a_local_route_adds_requirements_without_changing_the_skill(router):
    direct, placed = router.resolve("code.architecture"), router.resolve("code.discuss.architecture")
    assert placed.endpoint == direct.endpoint == "code.architecture"
    assert (placed.required_inputs, direct.required_inputs) == (["scope"], [])
    assert placed.inputs.schema == direct.inputs.schema
    assert (direct.caller, placed.caller.address) == (None, "code")
    assert [route.alias for route in placed.routes] == ["architecture"]


def test_an_attached_route_leads_to_another_instance(router):
    target = router.resolve("code.discuss.architecture.research")
    assert (target.endpoint, target.caller.address, target.routes) == ("research.investigate", "code", ())
    further = router.resolve("code.architecture.research.check")
    assert (further.endpoint, further.caller.address) == ("research.check", "research")
    assert code_of(router, "code.tools.architecture.research") == "unknown_skill"


@pytest.mark.parametrize(("address", "code"), [
    ("code.none", "unknown_skill"), ("code.discuss.none", "unknown_skill"), ("none.discuss", "unknown_instance"),
    ("code..discuss", "invalid_address"), ("ext:study", "invalid_address"), ("ext:none.x", "extension_not_installed"),
])
def test_wrong_addresses(router, address, code):
    assert code_of(router, address) == code


def test_routes_that_lead_back_are_refused(lab):
    lab.instance("code", "skills: {architecture: {use: {again: code.tools.architecture.again}}}\n")
    lab.instance("code/tools", "skills: {architecture: {use: {again: code.architecture.again}}}\n")
    error = lab.fails("open", "route_cycle", address="code.architecture.again")
    assert error["details"]["chain"] == ["code.architecture.again", "code.tools.architecture.again",
                                         "code.architecture.again"]
    # The skill itself opens and says that the route does not work.
    assert "Not available: Routes lead back" in lab.text("code.architecture")
    lab.fails("open", "route_limit", address="code" + ".x" * 5000)


def test_route_requirements_and_additions(lab):
    lab.fails("open", "schema_validation", address="code.discuss.architecture", inputs={"question": "x"})
    text = lab.text("code.discuss.architecture", inputs={"question": "x", "scope": "y"})
    ordered(text, "Required on this route: `scope`", "### From the extension `demo`", "Compare feasible designs.",
            "### From the calling skill", "Hand over a single paragraph.")
    assert "Use it when the direction" not in text
    assert "Hand over" not in lab.text("code.architecture")
    text = lab.text("code.discuss", inputs={"question": "the format"})
    ordered(text, "## use.architecture · `code.discuss.architecture`", "Select a design", "Required on this route",
            "Use it when the direction is agreed on the format.")
    assert "Hand over" not in text and "Compare feasible designs." not in text
    brief = lab.text("code.discuss.architecture", command="brief")
    ordered(brief, "Select a design", "## Inputs", "Required on this route: `scope`", "## Outputs", "[design]")
    assert "## Instructions" not in brief and "Current design work" not in brief


def test_switched_off_skills(lab):
    lab.instance("code", "skills: {architecture: false}\n")
    text = lab.text("code")
    assert "`code.discuss`" in text and "`code.architecture`" not in text
    for address in ("code.architecture", "code.discuss.architecture"):
        lab.fails("open", "skill_disabled", address=address)
        lab.fails("brief", "skill_disabled", address=address)
    assert "Not available: The skill architecture is switched off in code." in lab.text("code.discuss")
    assert lab.fails("open", "unknown_skill", address="code.none")["details"]["known"] == ["discuss"]


def test_one_off_call(lab):
    lab.ok("settings", address="research", name="depth", value="deep")
    text = lab.text("ext:study.investigate", **{"from": "code"}, inputs={"question": "Why?"})
    # No instance: no folder, no local settings; the caller supplies its own facts.
    ordered(text, "The example project publishes", "# ext:study.investigate", f"code: {lab.root}/src", "mode: human",
            "depth: normal", "Reconcile conflicting records.", "## use.check · `ext:study.investigate.check`")
    for absent in ("folder: /", "Shared evidence", "Record decisions", "Current design work"):
        assert absent not in text
    assert "Compare the cited wording." in lab.text("ext:study.investigate.check", **{"from": "code"})
    alone = lab.text("ext:study.investigate", inputs={"question": "Why?"})
    assert "Reconcile conflicting records." in alone and f"code: {lab.root}/src" not in alone
    lab.fails("open", "invalid_request", address="ext:study.investigate", work="x", **{"from": "code"})
    lab.fails("open", "extension_not_installed", address="ext:none.x", **{"from": "code"})
    lab.fails("open", "unknown_instance", address="ext:study.check", **{"from": "none"})
    brief = lab.text("ext:study.investigate", command="brief", **{"from": "code"})
    assert "Resolve a factual question" in brief


def test_core_skills_need_no_instance(bare):
    ordered(bare.text("ext:core.use-flowkit", inputs={"task": "Look around"}), "Working with FlowKit",
            "# ext:core.use-flowkit", "mode: human", "Use FlowKit")


def test_visibility_is_enforced_on_every_path(lab):
    attached = "skills: {architecture: {use: {research: research.investigate, once: 'ext:study.check'}}}\n"
    lab.instance("code", attached)
    assert "Verify a single claim" in lab.text("code.architecture")
    assert "`ext:study` — Answer questions with evidence — skills: investigate, check" in lab.text("code")
    lab.instance("code", "extensions: none\n" + attached)
    for address in ("ext:study.check", "research.check"):
        lab.fails("open", "not_visible", address=address, **{"from": "code"})
        lab.fails("brief", "not_visible", address=address, **{"from": "code"})
    lab.fails("open", "not_visible", address="code.architecture.research")
    lab.fails("open", "not_visible", address="code.architecture.once")
    text = lab.text("code.architecture")
    assert text.count("Not available:") == 2 and "Verify a single claim" not in text
    assert "ext:study" not in lab.text("code")
    # Its own extension and Core stay available; opening another instance directly is not a call.
    assert lab.text("ext:demo.discuss", **{"from": "code"})
    assert lab.text("research.check")


def test_an_extension_routes_to_another_extension(bare, make_method):
    caller = {**DEMO, "id": "caller", "assemblies": {"extra": {"text": "Mind {{task.question}}."}}, "skills": {
        "start": {"description": "Start", "instructions": {"text": "Begin."}, "use": {
            "verify": {"target": "ext:study.check", "instructions": "extra", "required_inputs": ["scope"]},
            "wrong": {"target": "ext:study.check", "required_inputs": ["none"]}}}}}
    caller.pop("entry")
    bare.ok("install", source=str(make_method(STUDY, STUDY_FILES)))
    bare.ok("install", source=str(make_method(caller)))
    bare.ok("connect", extension="caller", folder="a")
    ordered(bare.text("a.start"), "Verify a single claim", "Required on this route: `scope`",
            "Not available: a.start.wrong requires inputs that ext:study.check does not have: none.")
    bare.fails("open", "schema_validation", address="a.start.verify", inputs={"question": "x"})
    text = bare.text("a.start.verify", inputs={"question": "why", "scope": "all"})
    ordered(text, "mode: human", "Compare the cited wording.", "### From the calling skill", "Mind why.")
    bare.fails("open", "invalid_use", address="a.start.wrong")


def test_a_one_off_call_needs_no_instance_at_all(bare, make_method):
    bare.call("install", source=str(make_method({**DEMO, "skills": {"one": {
        "description": "One", "instructions": {"text": "Do it once."}}}})))
    assert "Do it once." in bare.text("ext:demo.one")
