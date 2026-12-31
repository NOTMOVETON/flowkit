"""Texts and facts that come from the project and its instances rather than from extensions."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from ..errors import KernelError
from ..extensions.approvals import Approvals
from ..extensions.model import Extension
from ..project.locations import Locations, TextSource
from ..project.tree import Instance, Project

_FACT_NAMES = {"code": "Code", "docs": "Documentation", "rules": "Repository rules"}


def working_folder(cwd: str) -> Path:
    """Read the working directory a wrapper reports for its session."""
    try:
        if Path(cwd).is_absolute():
            return Path(cwd).resolve()
    except (OSError, RuntimeError, ValueError):
        pass
    raise KernelError("invalid_path", "cwd must be an absolute folder.", path=cwd)


def facts_text(facts: Mapping[str, object]) -> str:
    """List the facts of ``project`` in an instance, one per line."""
    return "\n".join(f"- {_FACT_NAMES[key]}: `{facts[key]}`" for key in _FACT_NAMES if key in facts)


@dataclass(frozen=True)
class Sources:
    """Reads project texts for one answer. ``cwd`` is where the session works, when known."""

    project: Project
    approvals: Approvals
    cwd: Path | None = None

    @property
    def core(self) -> Extension:
        """The Core that ``core.<assembly>`` refers to."""
        return self.project.core

    def local_text(self, instance: Instance, source: TextSource, label: str) -> str:
        """Read text written in ``instance.yaml`` or in a file it names."""
        return Locations(self.project.root, self.approvals).read(instance.path, source, label)

    def project_instructions(self) -> str:
        """The instructions of ``flowkit.yaml``."""
        source = self.project.config.instructions
        return Locations(self.project.root, self.approvals).read(".", source, "instructions") if source else ""

    def repository_rules(self, instance: Instance) -> str:
        """The rules file of the repository the instance works on.

        It is left out when the session works inside that code, because the agent environment
        has already read the file there.
        """
        code = instance.facts.get("code")
        if "rules" not in instance.facts or (self.cwd and code and self.cwd.is_relative_to(code)):
            return ""
        return self.local_text(instance, TextSource(file=instance.config.project["rules"]), "project rules")

    def builtin(self, instance: Instance | None, name: str) -> str:
        """The text of a part the kernel supplies; empty when there is nothing to say."""
        if name == "project.description":
            return self.project.config.description or ""
        if name == "project.instructions":
            return self.project_instructions()
        if instance is None:
            return ""
        if name == "instance.metadata":
            return f"Instance: {instance.address}\nExtension: {instance.extension.ref}\n{instance.description}"
        if name == "project.rules":
            return self.repository_rules(instance)
        fact = name.removeprefix("project.")
        return facts_text({fact: instance.facts[fact]}) if fact in instance.facts else ""
