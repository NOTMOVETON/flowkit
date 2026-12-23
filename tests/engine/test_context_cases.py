"""Exercise the published context cases against the local engine."""

from pathlib import Path

import pytest
import yaml

from flowkit.engine.context import assemble
from flowkit.engine.model import EngineError
from flowkit.engine.packages import load_project


EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "engine"
CASES = yaml.safe_load((EXAMPLES / "context-cases.yaml").read_text(encoding="utf-8"))["cases"]
PROJECT_DESCRIPTION = "The example project publishes"
PROJECT_RULE = "Treat this example checkout as read-only"
DISCUSS_METHOD = "Compare the options with the user"


def assert_ordered(text, fragments):
    position = 0
    for fragment in fragments:
        found = text.find(fragment, position)
        assert found >= 0, f"Missing or out-of-order fragment {fragment!r} in:\n{text}"
        position = found + len(fragment)


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_published_context_cases(example_root, case):
    root = example_root
    project = load_project(root)
    sessions = {}
    for step in case["steps"]:
        if "change" in step:
            change = step["change"]
            (root / change["file"]).write_text(change["text"], encoding="utf-8")
            project = load_project(root)
        received = sessions.setdefault(step.get("session", "root"), {})
        previous = received.copy()
        mode = step.get("mode", "open")
        options = {
            key: step[key]
            for key in ("inputs", "full", "limit_bytes")
            if key in step
        }
        if "expect_error" in step:
            with pytest.raises(EngineError) as error:
                assemble(project, step.get("address"), mode=mode, received=received, **options)
            assert error.value.code == step["expect_error"]
            assert received == previous
            continue

        context = assemble(project, step.get("address"), mode=mode, received=received, **options)
        assert received == previous
        for fragment in step.get("contains", []):
            assert fragment in context.text
        for fragment in step.get("absent", []):
            assert fragment not in context.text
        assert_ordered(context.text, step.get("ordered", []))
        if mode != "brief":
            received.update(context.delivered)


def test_explicit_root_and_space_open_remain_available(example_project):
    project = example_project
    received = {}

    root = assemble(project, received=received)
    assert "lab.code" in root.text
    assert "lab.research" in root.text
    assert "sandbox.code" in root.text
    assert "Current design work" in root.text
    assert "Independent experiments" in root.text
    assert DISCUSS_METHOD not in root.text
    received.update(root.delivered)

    # Explicit root retrieval repeats its map even when that context was retained.
    repeated_root = assemble(project, received=received)
    assert "lab.code" in repeated_root.text
    assert "sandbox.code" in repeated_root.text
    received.update(repeated_root.delivered)

    branch = assemble(project, "lab", received=received)
    assert "Current design work" in branch.text
    assert "Record decisions in the lab documentation" in branch.text
    assert "lab.code" in branch.text
    assert "lab.research" in branch.text
    assert "sandbox.code" not in branch.text
    assert "Independent experiments" not in branch.text
    received.update(branch.delivered)

    fresh_branch = assemble(project, "lab", received={})
    assert "lab.code" in fresh_branch.text
    assert "sandbox.code" not in fresh_branch.text

    repeated_branch = assemble(project, "lab", received=received)
    assert "Record decisions in the lab documentation" in repeated_branch.text
    assert "lab.code" in repeated_branch.text
    assert "sandbox.code" not in repeated_branch.text


def test_explicit_reads_preserve_retained_parent_context(example_project):
    project = example_project
    address = "lab.code.discuss"
    received = {}
    first = assemble(project, address, received=received)
    assert PROJECT_DESCRIPTION in first.text
    assert PROJECT_RULE in first.text
    received.update(first.delivered)
    previous = received.copy()

    brief = assemble(project, "lab.code.discuss.architecture", mode="brief", received=received)
    assert "Select a design with supporting evidence" in brief.text
    assert "Compare feasible designs" not in brief.text
    assert received == previous

    explicit = assemble(project, "lab", received=received)
    assert "Record decisions in the lab documentation" in explicit.text
    received.update(explicit.delivered)
    after_read = assemble(project, address, received=received)
    assert DISCUSS_METHOD in after_read.text
    assert PROJECT_DESCRIPTION not in after_read.text
    assert PROJECT_RULE not in after_read.text

    # A separate agent context needs the same parent materials, regardless of earlier delivery.
    independent = assemble(project, address, received={})
    assert PROJECT_DESCRIPTION in independent.text
    assert PROJECT_RULE in independent.text
    assert DISCUSS_METHOD in independent.text


def test_unacknowledged_context_is_reissued(example_project):
    project = example_project
    received = {}
    address = "lab.code.discuss"
    first = assemble(project, address, received=received)
    assert first.delivered
    assert received == {}
    retry = assemble(project, address, received=received)
    assert first.text == retry.text
    assert first.delivered == retry.delivered
    received.update(retry.delivered)
    assert PROJECT_DESCRIPTION not in assemble(project, address, received=received).text


@pytest.mark.parametrize("first", ["lab", "lab.code.discuss"])
def test_sibling_instances_share_only_acknowledged_space_rules(example_project, first):
    instructions = "Record decisions in the lab documentation."
    initial = assemble(example_project, first)
    assert instructions in initial.text
    sibling = assemble(example_project, "lab.research.check", received=initial.delivered)
    assert instructions not in sibling.text
    assert "Instance: lab.research" in sibling.text
    assert "Compare the cited wording" in sibling.text
    assert instructions in assemble(example_project, "lab", received=initial.delivered).text
    assert instructions in assemble(
        example_project, "lab.research.check", received=initial.delivered, full=True,
    ).text
    other = assemble(example_project, "sandbox.code.discuss", received=initial.delivered)
    assert "Independent experiments." in other.text
    assert PROJECT_DESCRIPTION in other.text


def test_unicode_byte_budget_and_failure_do_not_mutate_received(example_project):
    project = example_project
    root = assemble(project)
    received = root.delivered.copy()
    snapshot = received.copy()
    inputs = {"question": "Как сохранить формат? 🧪"}
    address = "lab.code.discuss"
    context = assemble(project, address, inputs=inputs, received=received)
    assert inputs["question"] in context.text
    size = len(context.text.encode("utf-8"))
    assert size > len(context.text)
    assert received == snapshot

    exact = assemble(project, address, inputs=inputs, received=received, limit_bytes=size)
    assert exact.text == context.text
    assert exact.delivered == context.delivered
    assert received == snapshot

    with pytest.raises(EngineError) as error:
        assemble(project, address, inputs=inputs, received=received, limit_bytes=size - 1)
    assert error.value.code == "context_overflow"
    assert received == snapshot

    retry = assemble(project, address, inputs=inputs, received=received, limit_bytes=size)
    assert retry.text == context.text
    assert retry.delivered == context.delivered
