"""Two methods and a project for the assignment tests: ``design`` asks, ``study`` answers."""

from __future__ import annotations

from pathlib import Path

import yaml

from flowkit.kernel import api

FILE_INPUT = {"type": "object", "additionalProperties": False, "required": ["file"],
              "properties": {"file": {"type": "string"}}}
PATH_INPUT = {"type": "object", "additionalProperties": False, "required": ["path"],
              "properties": {"path": {"type": "string"}}}
DESIGN = {
    "format": 2, "id": "design", "version": "1.0.0", "description": "Design a published format",
    "entry": "order",
    "assemblies": {"order": {"text": "Discuss before you design."},
                   "handoff": {"text": "Hand over a single paragraph on {{task.question}}."}},
    "skills": {
        "discuss": {"description": "Choose a direction", "inputs": "brief.yaml",
                    "instructions": {"text": "Compare the options with the user."},
                    "use": {"architecture": {"required_inputs": ["scope"], "instructions": "handoff"}}},
        "architecture": {"description": "Select a design", "inputs": "brief.yaml", "outputs": "design.yaml",
                         "instructions": {"text": "Compare feasible designs."},
                         "delegation": {"context": ["project.description"]}},
    },
}
DESIGN_FILES = {
    "brief.yaml": "required: [question]\nproperties: {question: What to decide, scope: What is included}\n",
    "design.yaml": "required: [design]\nproperties: {design: The selected design}\n",
}
STUDY = {
    "format": 2, "id": "study", "version": "1.0.0", "description": "Answer questions with evidence",
    "state": {"works": "core.works"},
    "skills": {
        "investigate": {"description": "Resolve a factual question", "inputs": "brief.yaml", "outputs": "report.yaml",
                        "instructions": {"text": "Reconcile conflicting records."}, "use": ["check"]},
        "check": {"description": "Verify a single claim", "inputs": "brief.yaml", "outputs": "check.yaml",
                  "instructions": {"text": "Compare the cited wording."}},
    },
}
STUDY_FILES = {
    "brief.yaml": yaml.safe_dump({
        "required": ["question", "scope"],
        "properties": {
            "question": "What must be found out",
            "scope": {"oneOf": [{"type": "string"}, FILE_INPUT, PATH_INPUT]},
            "depth": {"type": "string", "enum": ["quick", "normal", "deep"]},
            "folder": "Folder of this instance", "code": "Code of the caller", "mode": "Who called"},
        "system": {"folder": "instance.folder", "code": "caller.project.code", "mode": "call.mode"},
        "settings": {"depth": "normal"}}, sort_keys=False),
    "report.yaml": "required: [finding, sources]\nproperties:\n  finding: The answer\n"
                   "  sources: {type: array, minItems: 1, items: {type: string}}\n",
    "check.yaml": "required: [observation]\nproperties: {observation: What was seen}\n",
}
PROJECT = """\
format: 2
description: The example project publishes a format.
instructions: Keep the example reproducible.
extensions: {design: {version: 1.0.0}, study: {version: 1.0.0}}
instances: [code, code/tools, research]
"""
CODE = """\
extension: design
description: Current design work
project: {code: ../src}
rules: Record decisions in the lab documentation.
skills:
  architecture: {add: Keep it local., use: {research: research.investigate}}
"""
RESEARCH = "extension: study\ndescription: Shared evidence\nrules: Quote the exact revision.\n"
INPUTS = {"question": "What changed?", "scope": "D7"}
PROBLEM = {"field": "inputs.scope", "expected": "D8", "actual": "D7", "request": "Provide D8"}


def write_method(folder: Path, manifest: dict, files: dict[str, str]) -> Path:
    """Write an extension folder."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in {**files, "extension.yaml": yaml.safe_dump(manifest, sort_keys=False)}.items():
        (folder / name).write_text(text, encoding="utf-8")
    return folder


class Lab:
    """A project driven through ``dispatch`` by several sessions."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def call(self, session: str, command: str, **args) -> dict:
        return api.dispatch(command, args, session=session, human=True, root=self.root)

    def ok(self, session: str, command: str, **args) -> dict:
        result = self.call(session, command, **args)
        assert result.pop("ok"), result
        return result

    def fails(self, session: str, command: str, code: str, **args) -> dict:
        result = self.call(session, command, **args)
        assert not result["ok"], result
        assert result["error"]["code"] == code, result
        return result["error"]

    def create(self, session: str, request_id: str, **args) -> dict:
        return self.ok(session, "assignments.create", request_id=request_id,
                       **{"address": "research.check", "inputs": INPUTS, **args})

    def complete(self, session: str, record: dict, request_id: str, observation: str = "Done") -> dict:
        return self.ok(session, "assignments.complete", id=record["id"], request_id=request_id,
                       outputs={"observation": observation})

    def opened(self, session: str, record: dict, **args) -> str:
        """Open an assignment and confirm the delivery, as a wrapper does."""
        result = self.ok(session, "open", assignment=record["id"], **args)
        if "token" in result:
            assert self.ok(session, "ack", token=result["token"])["acknowledged"]
        return result["text"]

    def work(self, name: str = "calc", *changes: str, session: str = "owner") -> None:
        """Register a work in ``research``, the instance of ``study``."""
        self.ok(session, "set", instance="research", target=f"works.{name}", changes=[f"title={name}", *changes])

    def works(self) -> dict:
        return yaml.safe_load((self.root / "research/state/works.yaml").read_text(encoding="utf-8"))["works"]

    def write(self, path: str, text: str) -> Path:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def instance(self, path: str, text: str) -> None:
        self.write(f"{path}/instance.yaml", "format: 1\n" + text)


def ordered(text: str, *fragments: str) -> None:
    """Assert that fragments appear one after another."""
    position = 0
    for fragment in fragments:
        found = text.find(fragment, position)
        assert found >= 0, f"Missing or out of order: {fragment!r} in\n{text}"
        position = found + len(fragment)
