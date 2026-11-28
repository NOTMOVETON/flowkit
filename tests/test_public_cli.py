"""Agent-facing commands, local traces and branch-safe subprocess limits."""

import shlex
import os
from urllib.parse import quote
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest

from flowkit import cli, packages
from flowkit.yamlio import dump, load

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
OMITTED_CONTEXT_FIELDS = {"run", "history", "configuration_digest", "input_snapshot", "result_snapshot"}


@pytest.fixture
def invoke(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "local"))
    workspace = tmp_path / "work"

    def run(*arguments, ok=True):
        monkeypatch.setattr(sys, "argv", ["flowkit", "--workspace", str(workspace), "--format", "yaml", *arguments])
        if ok:
            cli.main()
        else:
            with pytest.raises(SystemExit):
                cli.main()
        result = load(capsys.readouterr().out)
        assert result["ok"] is ok, result
        return result

    run("init", str(workspace))
    run("install", str(EXAMPLES / "portal/extension"))
    run("register", str(EXAMPLES / "portal"))
    return run


def test_guidance_and_instance_discovery_are_available_through_operations(invoke):
    guide = invoke("guide")["result"]
    assert guide == invoke("call", "guide.get")["result"]
    assert {"runs", "materials", "workspaces"} <= set(guide["topics"])
    for command in ("flowkit instances", "flowkit context INSTANCE --skill SKILL",
                    "flowkit start INSTANCE SKILL", "flowkit resume RUN", "flowkit delegate RUN ALIAS"):
        assert command in guide["instructions"]

    for topic in guide["topics"]:
        reference = invoke("guide", topic)["result"]
        assert reference == invoke("call", "guide.get", "--args", dump({"topic": topic}))["result"]
        assert reference["instructions"].startswith("# ")
        assert reference["instruction_source"]
    rejected = invoke("guide", "unknown", ok=False)
    assert "unknown" in rejected["error"]

    instances = invoke("instances")["result"]
    assert instances == invoke("call", "instance.list")["result"]
    assert instances["instances"] == [{
        "id": "portal", "extension": "slate@0.5.1", "directory": str(EXAMPLES / "portal"),
    }]
    assert invoke("context", instances["instances"][0]["id"])["result"]["entries"]


def test_guide_and_direct_context_default_to_readable_markdown(invoke, tmp_path):
    workspace = tmp_path / "work"

    def output(*arguments):
        response = subprocess.run(
            [sys.executable, "-m", "flowkit", "--workspace", str(workspace), *arguments],
            cwd=EXAMPLES.parent, capture_output=True, text=True,
        )
        assert response.returncode == 0, response.stdout + response.stderr
        return response.stdout

    guide = invoke("guide")["result"]["instructions"]
    assert output("guide").rstrip("\n") == guide.rstrip("\n")
    assert output("call", "guide.get").rstrip("\n") == guide.rstrip("\n")
    for topic in invoke("guide")["result"]["topics"]:
        instructions = invoke("guide", topic)["result"]["instructions"]
        assert output("guide", topic).rstrip("\n") == instructions.rstrip("\n")
        assert output("call", "guide.get", "--args", dump({"topic": topic})).rstrip("\n") == instructions.rstrip("\n")

    arguments = {"instance": "portal", "skill": "slate-discuss", "input": "Describe retries."}
    context = output("call", "skill.context", "--args", dump(arguments))
    assert "## Instructions" in context
    assert "## Input" in context and arguments["input"] in context
    assert "## Contract" in context
    assert "## Project context" in context and "discussion-07" in context
    assert not context.startswith("ok:")
    assert "input_snapshot:" not in context
    assert output("context", "portal", "--skill", "slate-discuss") == output(
        "call", "skill.context", "--args", dump({"instance": "portal", "skill": "slate-discuss"}),
    )

    run = invoke("start", "portal", "flowkit-slate", "--input", "Review retry handling.")["result"]
    resumed = output("resume", run["id"])
    assert resumed == output("call", "run.context", "--args", dump({"run": run["id"]}))
    assert "Review retry handling." in resumed
    assert "history:" not in resumed and "configuration_digest:" not in resumed


def test_delegation_and_exact_opt_in_trace(invoke, tmp_path):
    workspace = tmp_path / "work"
    db = tmp_path / "local/flowkit/trace.sqlite3"
    assert not db.exists()
    guide = invoke("guide")["result"]["instructions"]
    assert guide == (workspace / ".agents/skills/flowkit/SKILL.md").read_text()
    assert guide == packages.bundled_core()["files"]["skills/flowkit/SKILL.md"]
    start = invoke("--trace", "--actor", "lead", "start", "portal", "flowkit-slate", "--input", "focus")
    root = start["trace_id"]
    parent = start["result"]["id"]
    child = invoke("--trace-parent", root, "--actor", "lead", "delegate", parent, "slate-discuss",
                   "--revision", "1", "--input", "scenario")
    command = shlex.split(child["result"]["worker_command"])
    received = invoke("--format", "yaml", "--actor", "worker", *command[command.index("--trace-parent"):])
    worker = received["result"]
    assert OMITTED_CONTEXT_FIELDS.isdisjoint(worker)
    assert worker["input"]["input"] == "scenario"
    assert worker["input"]["roadmap"]["instance"] == "portal"
    assert "result" in worker["contract"]["outputs"]
    assert "extract-concepts" in worker["connections"]
    assert worker["connections"]["extract-concepts"]["describe"]["operation"] == "connection.describe"
    child_id = child["result"]["child"]["id"]
    full = invoke("--full-context", "resume", child_id)["result"]
    assert {"run", "history", "core_ontology", "instance_files"} <= full.keys()
    assert worker["input"] == full["run"]["input"]
    assert [layer["text"] for layer in worker["instructions"]] == [
        layer["text"] for layer in full["instructions"]
    ]
    with_details = invoke("trace", root, "--details")["result"]["calls"]
    assert [(x["actor"], x["depth"]) for x in with_details] == [("lead", 0), ("lead", 1), ("worker", 2)]
    assert with_details[-1]["response"] == received
    assert not list(workspace.rglob("trace.sqlite3"))
    assert db.stat().st_mode & 0o077 == 0
    summary = invoke("trace", child["trace_id"])["result"]["calls"]
    assert "response" not in summary[0]
    invoke("finish", child_id, "--revision", "1", "--result", "decision")
    resumed_context = invoke("--format", "yaml", "resume", parent)["result"]
    assert resumed_context["children"][0]["result"] == "decision"
    resumed = invoke("--full-context", "resume", parent)["result"]["run"]
    assert resumed["status"] == "active"
    invoke("finish", parent, "--revision", str(resumed["revision"]), "--result", "closed")


def test_context_discovers_instance_entries_without_runtime_metadata(invoke):
    started = invoke("start", "portal", "flowkit-slate")["result"]
    compact = invoke("context", "portal")["result"]
    full = invoke("--full-context", "context", "portal")["result"]
    assert {"instance", "entries", "project_state", "plans", "source_catalog", "runs"} <= compact.keys()
    assert {"configuration", "configuration_digest"}.isdisjoint(compact)
    assert compact["instance"] == "portal"
    assert compact["entries"] == full["entries"]
    assert "flowkit-slate" in compact["entries"]
    assert full["runs"][0]["id"] == started["id"]
    assert {"configuration", "core_ontology", "instance_files"} <= full.keys()


def test_direct_skill_context_keeps_instructions_and_supplied_input(invoke):
    args = {"instance": "portal", "skill": "slate-discuss"}
    compact = invoke("--format", "yaml", "context", "portal", "--skill", "slate-discuss")["result"]
    assert compact == invoke("--format", "yaml", "call", "skill.context", "--args", dump(args))["result"]
    assert "input" not in compact

    supplied = {"question": "How do we retry?", "context": "The request timed out."}
    args["input"] = supplied
    command = ("call", "skill.context", "--args", dump(args))
    direct = invoke("--format", "yaml", *command)["result"]
    full = invoke("--full-context", *command)["result"]
    assert direct == {**compact, "input": supplied}
    assert OMITTED_CONTEXT_FIELDS.isdisjoint(direct)
    assert {"core_ontology", "instance_files", "input_snapshot"} <= full.keys()
    assert [layer["text"] for layer in direct["instructions"]] == [
        layer["text"] for layer in full["instructions"]
    ]
    assert direct["instance_files"][0]["text"] == full["instance_files"][0]["text"]
    assert direct["core_ontology"]["instructions"]["text"] == full["core_ontology"]["instructions"]["text"]
    assert "question" in direct["contract"]["inputs"]


def test_compact_context_preserves_parameter_file_contents_and_core_rules(invoke, tmp_path):
    invoke("install", str(EXAMPLES.parent / "tests/fixtures/extensions/research"))
    constraints = tmp_path / "constraints.yaml"
    constraints.write_text("scope: public sources only\n")
    arguments = {
        "extension": "research@0.1.0", "skill": "flowkit-research",
        "parameters": {"constraints": str(constraints)}, "input": {"question": "Which sources?"},
    }
    command = ("call", "skill.context", "--args", dump(arguments))
    compact = invoke(*command)["result"]
    full = invoke("--full-context", *command)["result"]
    assert compact["parameters"] == full["parameters"]
    assert compact["parameter_files"]["constraints"]["content"] == constraints.read_text()
    assert compact["parameter_files"]["constraints"]["value"] == {"scope": "public sources only"}
    assert compact["core_ontology"]["instructions"]["text"] == full["core_ontology"]["instructions"]["text"]
    assert compact.get("interface", {}) == full.get("interface", {})
    assert OMITTED_CONTEXT_FIELDS.isdisjoint(compact)


def test_worker_command_renders_task_and_project_context_as_markdown(invoke, tmp_path):
    workspace = tmp_path / "work"
    report = workspace / "report.md"
    (workspace / "flowkit.yaml").write_text("instruction_report: report.md\n")
    start = invoke("start", "portal", "flowkit-slate")
    assignment = "Compare safe ways to retry a timed-out request."
    handoff = invoke("delegate", start["result"]["id"], "slate-discuss", "--revision", "1", "--input", assignment)

    command = shlex.split(handoff["result"]["worker_command"])
    response = subprocess.run(command, cwd=EXAMPLES.parent, capture_output=True, text=True)
    assert response.returncode == 0, response.stdout + response.stderr
    actual = response.stdout
    assert not actual.startswith("ok:")
    assert "## Instructions" in actual
    assert "Describe who acts, under what conditions" in actual
    assert "## Input" in actual and assignment in actual
    assert "## Contract" in actual
    assert "## Project context" in actual and "discussion-07" in actual
    assert "input_snapshot:" not in actual

    calls = invoke("trace", start["trace_id"], "--details")["result"]["calls"]
    assert calls[-1]["operation"] == "run.context"
    assert calls[-1]["response"]["rendered_output"] == actual

    output = report.read_text().rsplit("<summary>Output</summary>\n", 1)[1].splitlines()
    opening = output[1]
    assert opening.endswith("markdown")
    closing = opening.removesuffix("markdown")
    indent = closing[:len(closing) - len(closing.lstrip())]
    assert "\n".join(line.removeprefix(indent) for line in output[2:output.index(closing)]) + "\n" == actual


def test_instruction_report_follows_manual_worker_resume(invoke, tmp_path):
    workspace = tmp_path / "work"
    instance = tmp_path / "report instance"
    instance.mkdir()
    (instance / "instance.yaml").write_text(dump({
        "format_version": 1, "id": "report", "extension": "slate@0.5.1", "process": "process.yaml",
    }))
    (instance / "process.yaml").write_text(dump({
        "skills": ["parent"],
        "parent": {
            "instructions": "parent.md",
            "skills": ["discuss"],
            "discuss": {"use": "slate-discuss", "source": {"package": "slate@0.5.1"},
                        "caller": "caller instructions.md"},
        },
    }))
    parent_text = "Private parent instructions that were never returned."
    (instance / "parent.md").write_text(parent_text)
    caller_text = "Give the worker an exact scope."
    caller_file = instance / "caller instructions.md"
    caller_file.write_text(caller_text)
    invoke("register", str(instance))

    report = workspace / "reports/instructions.md"
    assert not report.exists()
    (workspace / "flowkit.yaml").write_text("instruction_report: reports/instructions.md\n")
    start_args = ("--actor", "lead", "start", "report", "parent", "--input", "Discuss the architecture.")
    start_response = invoke(*start_args)
    started = start_response["result"]
    start_report = report.read_text()
    assert caller_text not in start_report
    assert parent_text not in start_report

    input_file = instance / "architecture input.md"
    input_text = "Compare the available scenarios.\nUse existing contracts as constraints.\n"
    input_file.write_text(input_text)
    delegate_args = ("delegate", started["id"], "discuss", "--revision", str(started["revision"]),
                     "--input-file", str(input_file))
    delegate_response = invoke(*delegate_args)
    delegated = delegate_response["result"]
    assert delegated["caller"]["instructions"][0]["text"] == caller_text
    delegated_report = report.read_text()
    assert caller_text in delegated_report
    assert "skills/slate-discuss/SKILL.md" not in delegated_report

    edited_caller_text = "This edit was never returned to the caller."
    caller_file.write_text(edited_caller_text)
    edited_input_text = "This input edit was never sent to the worker."
    input_file.write_text(edited_input_text)
    resume_args = ("--format", "yaml", "--actor", "worker", "resume", delegated["child"]["id"])
    resume_response = invoke(*resume_args)
    resumed = resume_response["result"]
    assert resumed["input"] == input_text
    assert OMITTED_CONTEXT_FIELDS.isdisjoint(resumed)
    worker_text = resumed["instructions"][-1]["text"]
    assert next(line for line in worker_text.splitlines() if line.startswith("# ")) not in delegated_report

    content = report.read_text()
    lines = content.splitlines()
    calls = [index for index, line in enumerate(lines) if line.lstrip().startswith("- ` flowkit ")]
    assert len(calls) == 3
    commands = [shlex.join(("flowkit", "--workspace", str(workspace), "--format", "yaml", *args))
                for args in (start_args, delegate_args, resume_args)]
    for depth, (index, command) in enumerate(zip(calls, commands)):
        assert lines[index].startswith(f"{'  ' * depth}- ` {command} `")

    def blocks(section, indent):
        assert next(line for line in section if line.strip()) == f"{' ' * indent}<details>"
        details = dedent("\n".join(section)).split("</details>")
        assert not details.pop().strip()
        for block in details:
            assert block.lstrip().startswith("<details>")
            assert block.count("<details>") == block.count("<summary>") == 1
        return details

    def fenced_text(block, language):
        block_lines = block.splitlines()
        opening = next(i for i, line in enumerate(block_lines) if line.startswith("```") and line.endswith(language))
        closing = block_lines.index(block_lines[opening].removesuffix(language), opening + 1)
        return "\n".join(block_lines[opening + 1:closing])

    expected_inputs = (
        {"instance": "report", "skill": "parent", "input": "Discuss the architecture."},
        {"run": started["id"], "connection": "discuss", "revision": started["revision"],
         "input_file": str(input_file)},
        {"run": delegated["child"]["id"]},
    )
    responses = (start_response, delegate_response, resume_response)
    instruction_blocks = []
    for depth, (start, end) in enumerate(zip(calls, [*calls[1:], len(lines)])):
        input_block, *instructions, output_block = blocks(lines[start + 1:end], (depth + 1) * 2)
        assert "<summary>Input</summary>" in input_block
        assert "<summary>Output</summary>" in output_block
        assert load(fenced_text(input_block, "yaml")) == expected_inputs[depth]
        assert load(fenced_text(output_block, "yaml")) == responses[depth]
        if depth == 1:
            file_block = instructions.pop(0)
            assert "<summary>Input file" in file_block
            assert fenced_text(file_block, "text") == input_text.rstrip("\n")
        instruction_blocks.append(instructions)

    parent_blocks, caller_blocks, worker_blocks = instruction_blocks
    assert not parent_blocks
    caller_block, = caller_blocks
    assert caller_block.index("<summary>") < caller_block.index(caller_text) < caller_block.index(
        "(../../report%20instance/caller%20instructions.md)"
    )
    worker_instructions = [block for block in worker_blocks if "<summary>instructions · " in block]
    assert [fenced_text(block, "text") for block in worker_instructions] == [
        instruction["text"].removesuffix("\n") for instruction in resumed["instructions"]
    ]
    assert worker_instructions[-1].index(worker_text.removesuffix("\n")) < worker_instructions[-1].index(
        "(" + quote(os.path.relpath(EXAMPLES / "portal/extension/skills/slate-discuss/SKILL.md", report.parent)) + ")"
    )
    assert edited_caller_text not in content
    assert edited_input_text not in content
    assert parent_text not in content
    assert "## Returned instructions and context files" not in content
    assert "](#instruction-" not in content
    assert list(report.parent.iterdir()) == [report]


def test_limit_blocks_only_new_subprocess(invoke, tmp_path):
    (tmp_path / "work/flowkit.yaml").write_text("max_subprocess_depth: 1\n")
    root = invoke("start", "portal", "flowkit-slate")["result"]["id"]
    child = invoke("delegate", root, "slate-discuss", "--revision", "1")["result"]["child"]
    rejected = invoke("delegate", child["id"], "extract-concepts", "--revision", "1", ok=False)
    assert "max_subprocess_depth" in rejected["error"]
    resumed = invoke("--full-context", "resume", child["id"])["result"]["run"]
    assert resumed["revision"] == 1 and resumed["children"] == []
    assert invoke("call", "skill.context", "--args", f"{{run: {child['id']}, skill: extract-concepts}}")["ok"]


def test_trace_parent_is_validated_before_mutation(invoke):
    rejected = invoke("--trace-parent", "unknown", "start", "portal", "flowkit-slate", ok=False)
    assert "Unknown trace parent" in rejected["error"]
    assert invoke("call", "run.list")["result"]["runs"] == []
