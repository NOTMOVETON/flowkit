"""The rules one user applies to all uses of an extension."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any, Callable, Mapping

from ..errors import KernelError
from ..extensions.assemblies import section_leaves
from ..extensions.contracts import skill_inputs
from ..extensions.model import Extension
from ..extensions.templates import check_template
from ..fields import fields, mapping, name, string
from ..io import yaml
from ..io.files import lock, read_text, write_text
from ..io.paths import PRIVATE_FOLDERS, relative_path
from .instance import SkillRules, parse_skill_rules, skill_rule_checks
from .locations import TextSource, parse_text_source


@dataclass(frozen=True)
class UserRules:
    """One validated user rules file, including the texts it refers to."""

    path: Path
    rules: TextSource | None = None
    skills: Mapping[str, SkillRules] = field(default_factory=dict)
    _files: dict[str, str] = field(default_factory=dict)

    def text(self, source: TextSource, label: str) -> str:
        """Read a local or inline text and reuse the file as validated in this answer."""
        if source.file is None:
            return source.text or ""
        if source.file not in self._files:
            file = relative_path(source.file, label)
            if PRIVATE_FOLDERS & set(file.split("/")):
                raise KernelError("invalid_path", f"{label} must use a regular text file in {self.path.parent}.",
                                  field=label, path=source.file)
            path = self.path.parent / file
            base = Path(path.anchor)
            self._files[source.file] = read_text(base, path.relative_to(base).as_posix(), reject_hardlinks=True)
        return self._files[source.file]

    def describe(self, skill: str | None = None) -> dict[str, Any]:
        """Describe present rules and their declared text sources."""
        described: dict[str, Any] = {"file": str(self.path)}
        if self.rules is not None:
            described["rules"] = _source_data(self.rules)
        chosen = {key: _skill_data(value) for key, value in self.skills.items() if skill is None or skill == key}
        if chosen:
            described["skills"] = chosen
        return described


def _source_data(source: TextSource) -> dict[str, str] | str | None:
    return {"file": source.file} if source.file is not None else source.text


def _skill_data(rules: SkillRules) -> dict[str, Any] | bool:
    if rules.switch is not None:
        return rules.switch
    data: dict[str, Any] = {}
    if rules.add is not None:
        data["add"] = _source_data(rules.add)
    if rules.replace:
        data["replace"] = dict(rules.replace)
    if rules.use:
        data["use"] = dict(rules.use)
    return data


class UserRulesFile:
    """Read and edit the rules belonging to an extension id in the user's configuration."""

    def __init__(self, config: Path, identifier: str) -> None:
        self.path = config / "rules" / (name(identifier, "extension id") + ".yaml")
        if PRIVATE_FOLDERS.intersection(self.path.parts):
            raise KernelError("invalid_path", "Choose a regular user configuration folder outside private folders.",
                              path=str(self.path))
        self._root = Path(config.anchor)
        self._relative = self.path.relative_to(self._root).as_posix()

    def _read(self) -> str:
        try:
            return read_text(self._root, self._relative, reject_hardlinks=True)
        except KernelError as exc:
            if exc.code != "missing_file":
                raise
            return "{}\n"

    def _parse(self, raw: str, extension: Extension, core: Extension) -> UserRules:
        data = fields(yaml.load(raw, source=str(self.path)), ("rules", "skills"), "extension rules")
        if "skills" in data and data["skills"] is None:
            raise KernelError("invalid_value", "Expected a mapping in skills.", field="skills")
        rules = parse_text_source(data["rules"], "rules") if "rules" in data else None
        skills = {name(skill, "skill"): parse_skill_rules(value, f"skills {skill}", strict=True)
                  for skill, value in mapping(data.get("skills"), "skills").items()}
        parsed = UserRules(self.path, rules, skills)
        if rules is not None:
            parsed.text(rules, "rules")
        for skill, changes in skills.items():
            _require_skill(extension, skill)
            for check in skill_rule_checks(changes, skill, extension, core, parsed.text):
                check()
            _check_templates(parsed, changes, extension, core, skill)
        return parsed

    def _report(self, action: Callable[[], UserRules]) -> UserRules:
        try:
            return action()
        except KernelError as exc:
            source = str(self.path)
            raise KernelError(exc.code, f"{source}: {exc.message} Check the extension rules file.",
                              **{**exc.details, "source": source}) from exc

    def load(self, extension: Extension, core: Extension, *, skill: str | None = None) -> UserRules:
        """Read the rule file, confirming the requested skill if one was named."""
        if skill is not None:
            _require_skill(extension, skill)
        return self._report(lambda: self._parse(self._read(), extension, core))

    def append(self, extension: Extension, core: Extension, skill: str | None, text: str) -> UserRules:
        """Append text to one rule under the lock shared by all edits to this file."""
        if skill is not None:
            _require_skill(extension, skill)
        text = string(text, "add")
        return self._report(partial(self._append, extension, core, skill, text))

    def _append(self, extension: Extension, core: Extension, skill: str | None, text: str) -> UserRules:
        with lock(self._root, self._relative + ".lock"):
            raw = self._read()
            before = self._parse(raw, extension, core)
            existing = before.rules if skill is None else before.skills.get(skill, SkillRules()).add
            label = "rules" if skill is None else f"skills {skill} add"
            old = before.text(existing, label) if existing is not None else ""
            combined = "\n\n".join((old.rstrip("\n"), text)) if old else text

            def change(data: dict[str, Any]) -> None:
                if skill is None:
                    data["rules"] = combined
                    return
                skills = data.setdefault("skills", {})
                if skills.get(skill) is False:
                    raise KernelError("invalid_value", f"The skill {skill} is switched off. Re-enable its rules in "
                                      "the file before appending text.", field=f"skills {skill}")
                if skills.get(skill) is True:
                    skills[skill] = {}
                skills.setdefault(skill, {})["add"] = combined

            if raw == "{}\n":
                data: dict[str, Any] = {}
                change(data)
                edited = yaml.dump(data)
            else:
                edited = yaml.edit(raw, change, source=str(self.path))
            after = self._parse(edited, extension, core)
            write_text(self._root, self._relative, edited)
            return after


def _require_skill(extension: Extension, skill: str) -> None:
    if skill not in extension.manifest["skills"]:
        raise KernelError("unknown_skill", f"{extension.ref} has no skill {skill!r}. Choose a declared skill.",
                          skill=skill, known=sorted(extension.manifest["skills"]))


def _check_templates(rules: UserRules, changes: SkillRules, extension: Extension, core: Extension, skill: str) -> None:
    schema = skill_inputs(extension, skill, core).schema
    if changes.add is not None:
        label = f"skills {skill} add"
        check_template(rules.text(changes.add, label), schema, label)
    for assembly, section in changes.replace.items():
        label = f"skills {skill} replace {assembly}"
        if "text" in section:
            check_template(section["text"], schema, label)
        elif "file" in section:
            check_template(rules.text(TextSource(file=section["file"]), label), schema, label)
        else:
            for leaf in section_leaves(extension, section, core, label):
                if leaf.template:
                    check_template(leaf.content, schema, label)
