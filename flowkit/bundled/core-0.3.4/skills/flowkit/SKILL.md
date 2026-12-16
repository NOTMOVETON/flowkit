---
name: flowkit
description: Choose the project process, find and maintain connected knowledge, resume a saved assignment or design a reusable extension.
---

# Start with the requested outcome

Use `flowkit instances` to identify the project. Open `flowkit session open PROJECT --context` once; keep the returned `--session KEY` for subsequent calls. From elsewhere put `--workspace DIR` before the command. Below, commands omit the `flowkit` prefix.

- **Choose the work.** Match the request to `processes PROJECT` and read only the chosen `processes PROJECT NAME`. Follow local conditions and inherited constraints. A process is optional. For an assigned work item, use `work instructions PROJECT WORK` instead of inferring the assignment from the list. Use `skill brief PROJECT SKILL` to prepare a handoff; `skill instructions` gives the executor's procedure. Your environment runs agents, not FlowKit.
- **Look for conflicts.** Use `material find PROJECT WORD`, then `material impact PROJECT PATH`. Use the relative path (`docs/card.md`, not `cards/docs/card.md`). Read relevant editions with `read PROJECT ID@VERSION`. Add `--wiki` on find, impact or read for the enclosing wiki, not a connected service. Compare the rule with an example and a boundary case. Show conflicting evidence, recommend a resolution and ask only what changes the outcome. A new edition alone does not invalidate an old reference.
- **Maintain knowledge.** Reuse the owning note or choose the appropriate role and path yourself. Update related examples within scope. For plain Markdown (map 2), `material open PROJECT PATH` before editing, then `material save PROJECT PATH` in the same session. For map 1 use a separate draft and `place`. Show unexpected edits and ask before using or replacing them. Trust a successful receipt; do not re-read just to confirm the version. A discussion is not permission to implement. Publication is not human acceptance.
- **Improve the practice.** If the task exposes a missing rule or a reusable method, propose the smallest change. To design or add an extension, read `instructions pkg:core@0.3.4 'process.yaml#/skills/create-extension/views/full/task'`. Do not change lasting rules without authority.

Return the result, evidence and any remaining decision in the user's language. For details use `operations NAME` or `instructions pkg:core@0.3.4 skills/flowkit/references/materials.md`; replace the filename with `work.md`, `workspaces.md` or `upgrades.md` as needed. Keep diagnostic reports for explicit requests.
