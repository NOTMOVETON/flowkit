"""Extensions and helpers shared by the context tests."""

from __future__ import annotations

from pathlib import Path

import yaml

from flowkit.kernel import api
from flowkit.kernel.api import Kernel
from flowkit.kernel.io.paths import UserPaths

DEMO = {
    "format": 2, "id": "demo", "version": "1.0.0", "description": "Design a published format",
    "entry": "order",
    "assemblies": {"order": {"text": "Discuss before you design."},
                   "options": {"text": "Compare feasible designs."},
                   "limits": {"text": "Identify where the design stops working."},
                   "method": ["options", "limits"],
                   "handoff": {"text": "Hand over a single paragraph."},
                   "when": {"text": "Use it when the direction is agreed on {{task.question}}."}},
    "skills": {
        "discuss": {"description": "Choose a direction", "inputs": "brief.yaml",
                    "instructions": {"assemble": ["talk"], "talk": {"text": "Compare the options with the user."}},
                    "use": {"architecture": {"required_inputs": ["scope"], "assemble": ["when"],
                                             "instructions": "handoff"}}},
        "architecture": {"description": "Select a design with supporting evidence", "inputs": "brief.yaml",
                         "outputs": "design.yaml", "instructions": "method",
                         "delegation": {"context": ["project.description", "project.rules"]}},
    },
}
DEMO_FILES = {
    "brief.yaml": "required: [question]\nproperties: {question: What to decide, scope: What is included}\n",
    "design.yaml": "required: [design]\nproperties: {design: The selected design}\n",
}
STUDY = {
    "format": 2, "id": "study", "version": "1.0.0", "description": "Answer questions with evidence",
    "skills": {
        "investigate": {"description": "Resolve a factual question", "inputs": "brief.yaml", "outputs": "report.yaml",
                        "instructions": {"text": "Reconcile conflicting records."}, "use": ["check"]},
        "check": {"description": "Verify a single claim", "inputs": "brief.yaml",
                  "instructions": {"text": "Compare the cited wording."}},
    },
}
STUDY_FILES = {
    "brief.yaml": """\
# Use only the documents listed in scope.
required: [question]
properties:
  question: What must be found out
  scope: Permitted documents
  depth: {type: string, enum: [quick, normal, deep]}
  folder: Folder of this instance
  code: Code of the caller
  mode: Who called
system: {folder: instance.folder, code: caller.project.code, mode: call.mode}
settings: {depth: normal}
""",
    "report.yaml": "required: [finding, sources]\nproperties: {finding: The answer, sources: Exact revisions}\n",
}


def write_method(folder: Path, manifest: dict, files: dict[str, str]) -> Path:
    """Write an extension folder."""
    for name, text in {**files, "extension.yaml": yaml.safe_dump(manifest, sort_keys=False)}.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return folder


class ContextWorkspace:
    """A project driven through ``dispatch`` by several sessions."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def call(self, command: str, *, session: str | None = "main", **args) -> dict:
        return api.dispatch(command, args, session=session, human=True, root=self.root)

    def ok(self, command: str, *, session: str | None = "main", **args) -> dict:
        result = self.call(command, session=session, **args)
        assert result["ok"], result
        return result

    def fails(self, command: str, code: str, *, session: str | None = "main", **args) -> dict:
        result = self.call(command, session=session, **args)
        assert not result["ok"], result["text"]
        assert result["error"]["code"] == code, result
        return result["error"]

    def text(self, address: str | None = None, *, ack: bool = False, command: str = "open", **args) -> str:
        """Return the text of an answer and optionally confirm its delivery."""
        if address is not None:
            args["address"] = address
        result = self.ok(command, **args)
        if ack and "token" in result:
            assert self.ok("ack", session=args.get("session", "main"), token=result["token"])["acknowledged"]
        return result["text"]

    def write(self, path: str, text: str) -> Path:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def instance(self, path: str, extra: str = "", extension: str = "demo") -> None:
        self.write(f"{path}/instance.yaml", f"format: 1\nextension: {extension}\n{extra}")

    def connect(self, *paths: str) -> None:
        """Replace flowkit.yaml with one that declares both methods and these instances."""
        self.write("flowkit.yaml", "format: 2\nextensions: {demo: {version: 1.0.0}, study: {version: 1.0.0}}\n"
                   f"instances: [{', '.join(paths)}]\n")

    def kernel(self) -> Kernel:
        return Kernel(self.root, UserPaths.from_environment())


def ordered(text: str, *fragments: str) -> None:
    """Assert that fragments appear one after another."""
    position = 0
    for fragment in fragments:
        found = text.find(fragment, position)
        assert found >= 0, f"Missing or out of order: {fragment!r} in\n{text}"
        position = found + len(fragment)
