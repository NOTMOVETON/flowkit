"""What an instance changes in the instructions of its skills."""

from kernel_contexts import STUDY, STUDY_FILES, ordered

from flowkit.kernel.api import dispatch


def test_added_text_follows_the_extension(lab):
    lab.write("code/rules/more.md", "Check {{task.question}} twice.\n")
    lab.instance("code", "rules: Every skill rule\nskills: {architecture: {add: {file: rules/more.md}}}\n")
    text = lab.text("code.architecture", inputs={"question": "the format"})
    ordered(text, "# code.architecture", "the later one wins: the instructions of the extension, "
            "then those of the calling skill, then the user rules for the extension", "### From the extension `demo`",
            "Identify where the design", "### Rules of the instance `code`", "Every skill rule", "Check the format twice.")
    assert "Check the format" not in lab.text("code.discuss", inputs={"question": "the format"})
    # The addition belongs to the skill, also when a route leads to it, but not to other instances.
    assert "Check x twice" in lab.text("code.discuss.architecture", inputs={"question": "x", "scope": "y"})
    assert "twice" not in lab.text("code.tools.architecture", inputs={"question": "x"})


def test_replaced_assemblies(lab):
    lab.write("code/rules/limits.md", "Local limits for {{task.question}}.\n")
    lab.instance("code", "skills: {architecture: {replace: {limits: {file: rules/limits.md}}}}\n")
    text = lab.text("code.architecture", inputs={"question": "x"})
    ordered(text, "Compare feasible designs.", "Local limits for x.")
    assert "Identify where the design" not in text
    lab.instance("code", "skills: {architecture: {replace: {method: [limits, options]}}}\n")
    ordered(lab.text("code.architecture"), "Identify where the design", "Compare feasible designs.")
    lab.instance("code", "skills: {architecture: {replace: {method: {text: Only this.}}}}\n")
    text = lab.text("code.architecture")
    assert "Only this." in text and "Compare feasible designs." not in text


def test_a_replacement_must_name_a_used_assembly(lab):
    lab.instance("code", "skills: {architecture: {replace: {order: {text: x}}}}\n")
    error = lab.fails("open", "broken_instance", address="code.architecture")
    assert error["details"]["reason"]["code"] == "invalid_replacement"
    assert "`code` — demo — disabled:" in lab.text()
    assert lab.text("research.check")


def test_skill_sections_are_always_given(lab):
    text = lab.text("research.check", ack=True, inputs={"question": "x"})
    again = lab.text("research.check", inputs={"question": "x"})
    assert text.endswith(again) and "Compare the cited wording." in again


def test_operations_show_contracts_but_not_code(sample):
    sample.ok("connect", extension="sample", folder="a")
    text = sample.ok("open", address="a.investigate")["text"]
    ordered(text, "## operation.record · `call a record`", "Save a source", "Name of the source")
    assert "record.py" not in text
    brief = sample.ok("brief", address="a.record")
    ordered(brief["text"], "# a.record", "Save a source", "Inputs", "Name of the source")
    assert "token" not in brief
    sample.fails("open", "unknown_skill", address="a.record")
    sample.fails("brief", "invalid_request", address="a")


def test_results_leave_out_system_fields(lab, make_method):
    skills = {"frame": {"description": "Frame", "instructions": {"text": "Ask."}, "outputs": "brief.yaml"}}
    lab.ok("install", source=str(make_method({**STUDY, "version": "2.0.0", "skills": skills}, STUDY_FILES)))
    lab.write("flowkit.yaml", "format: 2\nextensions: {study: {version: 2.0.0}}\ninstances: [research]\n")
    ordered(lab.text("research.frame", command="brief"), "## Outputs", "What must be found out",
            "Leave out the fields under `system`.", "`assumptions`")


def test_commands_need_a_session_and_an_approval(lab):
    for command, args in (("open", {}), ("brief", {"address": "code.discuss"}), ("reset", {}), ("ack", {"token": "x"})):
        lab.fails(command, "invalid_session", session=None, **args)
        lab.fails(command, "invalid_session", session="two words", **args)
    lab.fails("ack", "invalid_delivery", token="x")
    lab.fails("open", "schema_validation", limit_bytes=0)
    lab.ok("revoke")
    lab.fails("open", "project_not_approved")
    lab.fails("brief", "project_not_approved", address="code.discuss")
    assert dispatch("open", {}, session="s", root=lab.root.parent)["error"]["code"] == "project_not_found"


def test_the_limit_counts_the_whole_answer(lab):
    size = len(lab.text("code.discuss").encode())
    assert lab.text("code.discuss", limit_bytes=size)
    error = lab.fails("open", "context_overflow", address="code.discuss", limit_bytes=size - 1)
    assert error["details"]["limit_bytes"] == size - 1 and error["details"]["required_bytes"] >= size
    lab.fails("brief", "context_overflow", address="code.discuss", limit_bytes=10)
