"""One-off skills carry guidance from the project they are asked to work for."""

import pytest
from kernel_contexts import DEMO, DEMO_FILES, STUDY, STUDY_FILES, ordered, write_method

_INPUTS = {"question": "External question"}
_ADDRESS = "ext:study.check"
_ROUTE = "code.architecture.once"
_SOURCE = """\
project: {code: ../src, docs: ../docs, rules: ../src/AGENTS.md}
places: {state: bookkeeping, archive: editions}
rules: {file: project-rules.md}
types: {memo: {description: A short finding, template: memo.md}}
skills:
  architecture:
    add: The source skill's unrelated instruction.
    replace:
      core.write_note: {file: note-rules.md}
      write_note: {text: A same-named source instruction.}
    use: {attached: 'ext:study.check'}
  discuss:
    replace: {core.write_note: {file: note-rules.md}}
"""


@pytest.fixture
def research(bare, make_method, user):
    """An instance with its own note conventions calls a study skill without connecting it."""
    source = {**DEMO, "assemblies": {**DEMO["assemblies"], "write_note": {"text": "Source assembly."},
                                     "note_policy": ["core.write_note"]},
              "skills": {"discuss": {**DEMO["skills"]["discuss"],
                  "instructions": ["order", "note_policy"]},
                  "architecture": {**DEMO["skills"]["architecture"],
                  "instructions": ["method", "write_note", "note_policy"], "use": {"once": {
                      "target": _ADDRESS, "instructions": {"text": "Return the route's evidence."}}}}}}
    external = {**STUDY, "assemblies": {"write_note": {"text": "The target's own note method."}},
                "skills": {**STUDY["skills"], "check": {**STUDY["skills"]["check"],
                    "instructions": ["write_note", "core.write_note"],
                    "delegation": {"context": ["project.instructions"]}}}}
    bare.ok("install", source=str(make_method(source, DEMO_FILES)))
    files = {**STUDY_FILES, "brief.yaml": STUDY_FILES["brief.yaml"].replace(
        "system:", "  evidence: {type: string, format: reference}\nsystem:")}
    bare.ok("install", source=str(make_method(external, files)))
    bare.connect("code", "code/tools")
    bare.write("flowkit.yaml", (bare.root / "flowkit.yaml").read_text() + "instructions: Cite the lab records.\n")
    bare.write("src/AGENTS.md", "Keep this checkout read-only.\n")
    bare.write("docs/guide.md", "Public handbook.\n")
    bare.write("code/memo.md", "# A finding\n")
    bare.write("code/project-rules.md", "Record findings in the caller's notes.\n")
    bare.write("code/note-rules.md", "Put the note for {{task.question}} in evidence/ as a memo.\n")
    bare.instance("code", _SOURCE)
    bare.instance("code/tools", "rules: An unrelated inner instance rule.\n")
    bare.write("code/map.yaml", """\
format: 1
folders:
  evidence: {about: Findings that belong to this team.}
  tools: {about: An unrelated inner instance folder.}
  tools/nested: {about: A folder of the inner instance.}
""")
    rules = user.config / "rules" / "demo.yaml"
    rules.parent.mkdir(parents=True, exist_ok=True)
    rules.write_text("rules: Follow the user's note style.\n", encoding="utf-8")
    return bare


def test_direct_call_gets_project_guidance_without_changing_the_skill(research):
    text = research.text(_ADDRESS, **{"from": "code"}, inputs=_INPUTS)
    ordered(text, "Cite the lab records.", "## The project of the caller", "Instance: `code`",
            f"Folder: `{research.root}/code`", f"- Code: `{research.root}/src`",
            f"- Documentation: `{research.root}/docs`", "FlowKit state:", "/code/bookkeeping",
            "FlowKit archive:", "/code/editions", "`evidence/` — Findings", "`memo` — A short finding",
            "/code/memo.md", "# ext:study.check", "question: External question", "depth: normal",
            "The target's own note method.", "## Writing a note", "Follow the user's note style.",
            "Record findings in the caller's notes.", "Keep this checkout read-only.", "### Writing notes for `code`",
            "Put the note for {{task.question}} in evidence/ as a memo.")
    for absent in ("A same-named source instruction", "The source skill's unrelated instruction", "An unrelated inner",
                   "A folder of the inner instance", "folder: /", "## Skills"):
        assert absent not in text
    alone = research.text(_ADDRESS, inputs=_INPUTS, session="alone")
    assert "The target's own note method." in alone and "Cite the lab records." in alone
    assert "## The project of the caller" not in alone and "Follow the user's note style." not in alone
    brief = research.text(_ADDRESS, command="brief", **{"from": "code"})
    assert "## Inputs" in brief and "## The project of the caller" not in brief


@pytest.mark.parametrize("address", [_ROUTE, "code.architecture.attached"])
def test_a_use_route_selects_the_caller_and_its_own_note_rule(research, address):
    text = research.text(address, **{"from": "code.tools"}, inputs=_INPUTS)
    ordered(text, "Instance: `code`", f"# {address}", "The target's own note method.")
    if address == _ROUTE:
        ordered(text, "The target's own note method.", "Return the route's evidence.", "Follow the user's note style.")
    ordered(text, "Follow the user's note style.", "Record findings in the caller's notes.",
            "### Writing notes for `code.architecture`", "Put the note for {{task.question}} in evidence/")
    assert "An unrelated inner instance rule" not in text


@pytest.mark.parametrize("address,source", [(_ADDRESS, {"from": "code"}), (_ROUTE, {})])
def test_delegation_includes_context_once_and_keeps_the_target_contract(research, address, source):
    record = research.ok("assignments.create", session="caller", address=address, inputs=_INPUTS,
                         request_id="research", delegate=True, instructions="Return the finding today.", **source)
    assert record["instance"] is None
    opening = {"session": "executor", "assignment": record["id"]}
    first = research.ok("open", **opening)
    text = first["text"]
    assert text.count("Cite the lab records.") == 1
    ordered(text, "Cite the lab records.", "## The project of the caller", f"# {address}", "mode: agent",
            "The target's own note method.", "Follow the user's note style.", "Keep this checkout read-only.",
            "Put the note for", "Return the finding today.", "## Assignment")
    assert research.ok("open", **opening)["text"] == text
    research.ok("ack", session="executor", token=first["token"])
    next_text = research.ok("open", **opening)["text"]
    assert "Cite the lab records." not in next_text and "Put the note for" not in next_text
    research.write("code/note-rules.md", "Put new notes in the review folder.\n")
    ordered(research.ok("open", **opening)["text"], "The target's own note method.",
            "Put new notes in the review folder.", "Return the finding today.")
    research.fails("assignments.complete", "schema_validation", id=record["id"], session="executor",
                   request_id="bad", outputs={"design": "not the target result"})
    completed = research.ok("assignments.complete", id=record["id"], session="executor", request_id="good",
                            outputs={"result": "The finding."})
    assert completed["status"] == "completed"


def test_no_project_guidance_crosses_visibility_or_reads_a_secret(research):
    research.instance("code", _SOURCE.replace("../src/AGENTS.md", "../.secrets/private") + "extensions: none\n")
    research.write(".secrets/private", "A test value that must not be delivered.")
    for address, source in ((_ADDRESS, {"from": "code"}), (_ROUTE, {})):
        research.fails("open", "not_visible", address=address, **source)
        research.fails("assignments.create", "not_visible", address=address, inputs=_INPUTS, delegate=True,
                       request_id="hidden", **source)
    research.instance("code", _SOURCE.replace("../src/AGENTS.md", "../.secrets/private"))
    text = research.text(_ADDRESS, **{"from": "code"}, inputs=_INPUTS)
    assert "A test value" not in text and ".secrets/private" not in text and "Keep this checkout" not in text


def test_acknowledged_caller_rules_share_delivery_with_instance_entry(research):
    research.text("code", ack=True)
    opening = {"address": _ADDRESS, "from": "code", "inputs": _INPUTS}
    first = research.ok("open", **opening)
    assert "Put the note for" in first["text"]
    for received in ("Follow the user's note style", "Record findings", "Keep this checkout"):
        assert received not in first["text"]
    research.ok("ack", token=first["token"])
    research.write("code/project-rules.md", "Only keep verified findings.\n")
    ordered(research.ok("open", **opening)["text"], "The target's own note method.", "Only keep verified findings.")
    full = research.ok("open", **opening, full=True)["text"]
    research.fails("open", "context_overflow", **opening, full=True, limit_bytes=len(full.encode()) - 1)
    fitted = research.ok("open", **opening, full=True, budget=len(full) - 1)
    assert fitted["omitted"] == [_ADDRESS]
    assert f"`open {_ADDRESS} --from code` without a budget" in fitted["text"]
    assert "Put the note for" not in fitted["text"] and "Only keep verified findings." not in fitted["text"]


def test_repository_text_is_omitted_when_the_agent_reads_it(research):
    text = research.text(_ADDRESS, **{"from": "code"}, cwd=str(research.root / "src"), inputs=_INPUTS)
    assert f"- Repository rules: `{research.root}/src/AGENTS.md`" in text
    assert "Keep this checkout read-only." not in text


def test_a_direct_call_does_not_choose_between_different_note_rules(research):
    own = _SOURCE.replace("    replace: {core.write_note: {file: note-rules.md}}",
                          "    replace: {core.write_note: {text: Record a discussion in the agenda.}}")
    research.instance("code", own)
    direct = research.text(_ADDRESS, **{"from": "code"}, inputs=_INPUTS)
    assert "Record findings in the caller's notes." in direct
    assert "Put the note for" not in direct and "Record a discussion in the agenda" not in direct
    routed = research.text(_ROUTE, inputs=_INPUTS)
    assert "Put the note for" in routed and "Record a discussion in the agenda" not in routed


def test_the_user_can_set_note_rules_for_the_calling_extension(research, user):
    own = _SOURCE.replace("      core.write_note: {file: note-rules.md}\n", "")
    research.instance("code", own.replace("  discuss:\n    replace: {core.write_note: {file: note-rules.md}}\n", ""))
    folder = user.config / "rules"
    (folder / "demo.yaml").write_text("""\
rules: Follow the user's note style.
skills:
  discuss: {replace: {core.write_note: {file: user-notes.md}}}
  architecture: {replace: {core.write_note: {file: user-notes.md}}}
""", encoding="utf-8")
    (folder / "user-notes.md").write_text("Use the user note template.\n", encoding="utf-8")
    for address, source in ((_ADDRESS, {"from": "code"}), (_ROUTE, {})):
        text = research.text(address, **source, inputs=_INPUTS)
        ordered(text, "The target's own note method.", "Follow the user's note style.", "Use the user note template.")
        assert "Put the note for" not in text


def test_a_visible_external_skill_cannot_read_a_hidden_note_reference(research, make_method):
    hidden = {**STUDY, "id": "vault"}
    research.ok("install", source=str(make_method(hidden, STUDY_FILES)))
    research.ok("connect", extension="vault", folder="vault")
    research.write("vault/plans.md", "# Private plans\n")
    research.ok("register", instance="vault", paths=["plans.md"])
    research.instance("code", _SOURCE + "extensions: {only: [study]}\n")
    inputs = {**_INPUTS, "evidence": "vault:plans"}
    research.fails("open", "not_visible", address=_ADDRESS, inputs=inputs, **{"from": "code"})
    research.fails("assignments.create", "not_visible", address=_ROUTE, inputs=inputs, request_id="hidden-note",
                   delegate=True)


def test_a_calling_extension_assembly_cannot_supply_a_hardlinked_file(bare, make_method):
    method = {**DEMO, "assemblies": {**DEMO["assemblies"], "notes": {"file": "notes.md"}},
              "skills": {**DEMO["skills"], "architecture": {**DEMO["skills"]["architecture"],
                  "instructions": ["method", "core.write_note"]}}}
    working = write_method(bare.root / "method", method, DEMO_FILES)
    secret = bare.write(".secrets/private", "A test value that must not be delivered.")
    (working / "notes.md").hardlink_to(secret)
    bare.ok("install", source=str(make_method(STUDY, STUDY_FILES)))
    bare.write("flowkit.yaml", "format: 2\nextensions: {demo: {path: method}, study: {version: 1.0.0}}\n"
               "instances: [code]\n")
    bare.instance("code", "skills: {architecture: {replace: {core.write_note: [notes]}}}\n")
    refused = bare.fails("open", "invalid_path", address=_ADDRESS, inputs=_INPUTS, **{"from": "code"})
    assert "A test value" not in refused["message"]


def test_repository_rules_cannot_read_a_hardlinked_file(research):
    secret = research.write(".secrets/private", "A test value that must not be delivered.")
    rules = research.root / "src/AGENTS.md"
    rules.unlink()
    rules.hardlink_to(secret)
    refused = research.fails("open", "invalid_path", address=_ADDRESS, inputs=_INPUTS, **{"from": "code"})
    assert "A test value" not in refused["message"]


def test_a_hardlinked_note_template_is_not_proposed(research):
    secret = research.write(".secrets/private", "A test value that must not be delivered.")
    template = research.root / "code/memo.md"
    template.unlink()
    template.hardlink_to(secret)
    text = research.text(_ADDRESS, **{"from": "code"}, inputs=_INPUTS)
    assert "A short finding" in text and "A test value" not in text and "code/memo.md" not in text


@pytest.mark.parametrize("address,source", [(_ADDRESS, {"from": "code"}), (_ROUTE, {})])
@pytest.mark.parametrize("outer", ['{text: Put notes in the new lab register.}', '[core.write_note]'])
def test_a_replaced_enclosing_assembly_never_forwards_a_shadowed_note_rule(research, address, source, outer):
    own = _SOURCE.replace("      core.write_note: {file: note-rules.md}",
                          f"      note_policy: {outer}\n"
                          "      core.write_note: {text: Put notes in the retired lab register.}")
    research.instance("code", own.replace("  discuss:\n    replace: {core.write_note: {file: note-rules.md}}",
                                          "  discuss: false"))
    ordinary = research.text("code.architecture", full=True)
    marker = "Put notes in the new lab register." if outer.startswith("{") else "## Writing a note"
    assert marker in ordinary and "retired lab register" not in ordinary
    opened = research.text(address, **source, inputs=_INPUTS, full=True)
    assert "retired lab register" not in opened and "### Writing notes for" not in opened
    assignment = research.ok("assignments.create", address=address, inputs=_INPUTS, request_id="research",
                             delegate=True, **source)
    delegated = research.ok("open", session="worker", assignment=assignment["id"])["text"]
    assert "retired lab register" not in delegated and "### Writing notes for" not in delegated


def test_a_shadowed_use_does_not_block_a_shared_note_rule(research):
    own = _SOURCE.replace("    replace: {core.write_note: {file: note-rules.md}}",
                          "    replace: {note_policy: {text: Inspect past registrations.}}")
    research.instance("code", own)
    discussion = research.text("code.discuss", full=True)
    assert "Inspect past registrations." in discussion and "## Writing a note" not in discussion
    direct = research.text(_ADDRESS, **{"from": "code"}, inputs=_INPUTS, full=True)
    ordered(direct, "### Writing notes for `code`", "Put the note for {{task.question}} in evidence/ as a memo.")
