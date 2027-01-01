"""Project guidance that accompanies a one-off skill called from an instance."""

from __future__ import annotations

from pathlib import Path
import stat
from typing import Any, Mapping

from ..errors import KernelError
from ..io.paths import real_path
from ..project.tree import Instance
from ..storage.api import StorageService
from .parts import Owner, assembly_use, expand
from .routing import instance_skill_rules, skill_rules, user_skill_rules
from .sources import Sources, facts_text

_NOTE_RULE = "core.write_note"

CALLER_PRIORITY = (
    "When texts disagree, the assignment takes priority, then the rules of the calling instance and its "
    "repository, then project instructions, then user rules, then the calling skill's route instructions, "
    "then the extension's instructions. Follow the skill's contracts throughout."
)


def project_text(storage: StorageService, instance: Instance, facts: Mapping[str, str] | None = None) -> str:
    """Show the caller's project paths, the purposes of its folders and its note types."""
    lines = ["## The project of the caller", "", f"Instance: `{instance.address}`", f"Folder: `{instance.folder}`"]
    paths = facts_text(instance.facts if facts is None else facts)
    if paths:
        lines.extend(("", paths))
    lines.extend(("", *(f"- FlowKit {name}: `{path}`" for name, path in instance.places.items())))
    lines.extend(_folders(storage, instance))
    lines.extend(("", "### Note types"))
    for item in storage.types_of(instance):
        lines.append(f"- `{item['name']}` — {item['description']}")
        if "when" in item:
            lines.append(f"  {item['when']}")
        if (template := item.get("template")) and _usable_template(Path(template)):
            lines.append(f"  Template: `{template}`")
    return "\n".join(lines)


def _usable_template(path: Path) -> bool:
    try:
        info = path.stat()
    except OSError:
        return False
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def _folders(storage: StorageService, instance: Instance) -> list[str]:
    try:
        described = storage.maps.of(instance).folders
    except KernelError:
        return ["", f"The map could not be read. Check it with `flowkit problems {instance.address}`."]
    lines = []
    for path, folder in described.items():
        try:
            storage.note_path(instance, path)
            if real_path(instance.folder, path) == instance.folder / path:
                lines.append(f"- `{path}/` — {folder.about}" if folder.about else f"- `{path}/`")
        except KernelError:
            continue
    return ["", "### Described folders", "", *lines] if lines else []


def note_rules(owner: Owner, sources: Sources, skill: str | None) -> str:
    """Show the applicable Core note-writing override separately from the callee's method.

    A direct call identifies an instance, so only a replacement shared by all its enabled note-writing
    skills applies. A routed call identifies the actual skill. Its brief stays with it.
    """
    assert owner.instance is not None
    replacement = _note_replacement(owner, sources, skill)
    if replacement is None:
        return ""
    address = f"{owner.address}.{skill}" if skill else owner.address
    spec, from_user = replacement
    parts = expand(owner, [{"assemble": [_NOTE_RULE]}], sources, where=f"{address} note rules",
                   replace={} if from_user else {_NOTE_RULE: spec},
                   user_replace={_NOTE_RULE: spec} if from_user else {}, reject_hardlinks=True)
    texts = [part.text for part in parts if part.text.strip()]
    return f"### Writing notes for `{address}`\n\n" + "\n\n".join(texts) if texts else ""


def _note_replacement(owner: Owner, sources: Sources, skill: str | None) -> tuple[dict[str, Any], bool] | None:
    skills = owner.extension.manifest["skills"]
    candidates = (skill,) if skill is not None else (name for name in skills if skill_rules(owner, name).enabled)
    rules = [(name, instance_skill_rules(owner, name).replace, user_skill_rules(owner, name).replace)
             for name in candidates]
    if not any(_NOTE_RULE in local or _NOTE_RULE in user for _, local, user in rules):
        return None
    chosen = None
    for name, local, user in rules:
        original, replaced = assembly_use(owner, skills[name]["instructions"], sources, _NOTE_RULE,
                                          where=f"{owner.address}.{name} instructions", replace=local,
                                          user_replace=user)
        if not replaced:
            if original:
                return None
            continue
        rule = (local[_NOTE_RULE], False) if _NOTE_RULE in local else (user[_NOTE_RULE], True)
        if chosen is not None and chosen != rule:
            return None
        chosen = rule
    return chosen
