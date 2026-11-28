"""Shared FlowKit material instructions and the bundled ontology."""

from functools import lru_cache
from pathlib import Path

from . import materials, packages
from .storage_error import FlowError


SKILL_RESOURCE = "skills/flowkit/SKILL.md"
SKILL_SOURCE = Path(__file__).parent / "bundled" / "core" / SKILL_RESOURCE
GUIDE_TOPICS = {
    "runs": "Assignments, instructions, delegation, and progress",
    "workspaces": "Setup, instances, plans, and operation discovery",
    "materials": "Reading, publishing, versions, and relationships",
}


@lru_cache(maxsize=1)
def material_instructions():
    return (Path(__file__).parent / "bundled" / "materials.md").read_text(encoding="utf-8")


def core_context(core):
    version = core["manifest"]["version"]
    describe = {"operation": "material.describe", "args": {"extension": core["id"]}, "required": ["type"]}
    note = materials.describe(core, f"core.note@{version}", include_relations=True)
    return {
        "package": core["id"],
        "material_types": list(core["manifest"]["material_types"]),
        "material_describe": describe,
        "instructions": {"source": "flowkit/bundled/materials.md", "text": material_instructions()},
        "note": note,
    }


def agent_guide():
    return packages.bundled_core()["files"][SKILL_RESOURCE]


def guide(topic=None):
    if topic is not None and topic not in GUIDE_TOPICS:
        raise FlowError(f"Unknown guide topic {topic!r}. Available topics: {', '.join(GUIDE_TOPICS)}")
    resource = f"skills/flowkit/references/{topic}.md" if topic else SKILL_RESOURCE
    return {
        "instructions": packages.bundled_core()["files"][resource],
        "instruction_source": str(SKILL_SOURCE.parent / "references" / f"{topic}.md") if topic else str(SKILL_SOURCE),
        "topics": GUIDE_TOPICS,
    }
