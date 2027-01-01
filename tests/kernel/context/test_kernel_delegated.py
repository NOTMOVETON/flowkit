"""The context of an executor that works in a session of its own."""

import pytest
from kernel_contexts import ordered

from flowkit.kernel.context.parts import Part
from flowkit.kernel.context.render import compose_delegated
from flowkit.kernel.errors import KernelError


@pytest.fixture
def delegated(lab):
    def compose(address, *, inputs=None, **options):
        kernel = lab.kernel()
        return compose_delegated(kernel, kernel.project(), "worker", address,
                                 inputs={"question": "Why?", "scope": "All"} if inputs is None else inputs, **options)
    return compose


def test_layers_of_a_delegated_skill(lab, delegated):
    lab.instance("code", """\
project: {code: ../src, rules: ../src/AGENTS.md}
rules: Record decisions in the lab documentation.
skills: {architecture: {add: Keep it local.}}
""")
    context = delegated("code.discuss.architecture", instructions="Answer {{literally}} today.")
    ordered(context.text,
            "The example project publishes", "Treat this checkout as read-only.",  # delegation.context
            "## The project of the caller", f"- Code: `{lab.root}/src`", "- Repository rules:",
            "# code.discuss.architecture", "question: Why?", "Required on this route: `scope`",
            "### From the extension `demo`", "Compare feasible designs.",
            "### From the calling skill", "Hand over a single paragraph.",
            "### Rules of the instance `code`", "Record decisions in the lab documentation.", "Keep it local.",
            "### From the assignment", "Answer {{literally}} today.")
    # Nothing more of the entries and nothing of the calling skill.
    for absent in ("Working with FlowKit", "Keep the example reproducible", "Discuss before you design",
                   "Compare the options with the user", "## Skills", "Use it when the direction"):
        assert absent not in context.text
    # What the entries give as well is remembered under their slots.
    assert set(context.delivered) == {":context:description", "code:context:repository", "code:context:rules"}


def test_the_caller_in_another_instance_supplies_its_facts(lab, delegated):
    text = delegated("code.architecture.research").text
    ordered(text, "## The project of the caller", f"- Code: `{lab.root}/src`", "# code.architecture.research",
            f"folder: {lab.root}/research", f"code: {lab.root}/src", "mode: agent", "Reconcile conflicting records.")
    assert "Record decisions" not in text
    same = delegated("research.investigate", caller="code").text
    ordered(same, "## The project of the caller", f"code: {lab.root}/src")
    assert "## The project of the caller" not in delegated("research.investigate").text


def test_explicit_additions_and_facts_win(delegated):
    text = delegated("code.discuss.architecture", caller_facts={"docs": "/published/docs"},
                     caller_additions=[Part("saved", "As agreed for {{task.question}}", template=True)]).text
    ordered(text, "- Documentation: `/published/docs`", "### From the calling skill", "As agreed for Why?")
    assert "- Code:" not in text and "Hand over" not in text
    text = delegated("code.discuss.architecture", caller_facts={}, caller_additions=()).text
    assert "The project of the caller" not in text and "From the calling skill" not in text


def test_a_one_off_call_can_be_delegated(lab, delegated):
    text = delegated("ext:study.check", caller="code").text
    ordered(text, "Keep the example reproducible.", "## The project of the caller", "# ext:study.check",
            "Compare the cited wording.", "Record decisions in the lab documentation.")
    assert "Rules of the instance" not in text
    alone = delegated("ext:study.check").text
    assert "The project of the caller" not in alone and "Keep the example reproducible." not in alone


@pytest.mark.parametrize(("options", "code"), [
    ({"inputs": {}}, "schema_validation"), ({"inputs": {"question": "x"}}, "schema_validation"),
    ({"limit_bytes": 100}, "context_overflow"), ({"work": "calc"}, "unknown_part"),
])
def test_refusals(delegated, options, code):
    with pytest.raises(KernelError) as caught:
        delegated("code.discuss.architecture", **options)
    assert caught.value.code == code
