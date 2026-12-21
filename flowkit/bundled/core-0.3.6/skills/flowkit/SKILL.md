---
name: flowkit
description: Find project rules and knowledge, resume a task, prepare a handoff or create a reusable extension.
---

# Start with the requested outcome

Use `flowkit instances` if the project is unclear. For a new project, use `flowkit project templates EXACT` to check the installed package's options, then `flowkit project create EXACT TEMPLATE ID PATH`. Review the generated files, clarify the choices that matter, and run `flowkit register PATH`. Select only the practices and resources the project needs.

For a registered project, open `flowkit session open PROJECT --context` once. Pass `--session KEY` to subsequent calls and `--workspace DIR` before the command when outside the workspace. Below, omit the `flowkit` prefix.

- **Choose.** For an assignment read `work instructions PROJECT WORK`. Otherwise follow local rules and choose an applicable process if one exists (`processes PROJECT NAME`). See immediate options with `skill children PROJECT PATH`. Read `skill brief` or a declared `skill view PROJECT PATH contract` before delegating, `skill instructions PROJECT PATH` to execute. The exact path matters. Only your agent environment can launch a worker.
- **Clarify.** Find relevant knowledge with `material find PROJECT WORD` and `material impact PROJECT PATH` (paths relative to the project). Use `read PROJECT ID@VERSION` for evidence. Add `--wiki` to search or read in the enclosing wiki, not a connected service. Show a concrete conflict, recommend a resolution and ask only what changes the outcome. A new edition alone does not invalidate a reference.
- **Continue.** For several threads use `work overview PROJECT`, then `work show PROJECT WORK` or `roadmap show PROJECT PLAN --item ID`. Track only work worth resuming. Replace its position with `work update PROJECT WORK --revision N --situation TEXT`; keep the next unresolved question, not a diary. Discussion is not permission to implement.
- **Edit.** Choose the owning note and update affected examples within scope. For plain Markdown use `material open PROJECT PATH`, edit the body, then `material save PROJECT PATH` in the same session. For older maps use a separate draft and `place`. Show unexpected edits and ask before using or replacing them. Trust the receipt. Do not inspect or edit internal indexes, trees, plans, archives or logs. Ask the CLI for missing details. Publication is not acceptance.

Suggest improvements to repeated practice. For extension authoring use `instructions pkg:core@0.3.6 'process.yaml#/skills/create-extension/views/full/task'`. For details use `operations NAME` or `instructions pkg:core@0.3.6 skills/flowkit/references/work.md` (also `materials.md`, `workspaces.md`, `upgrades.md`). Give the user the outcome and remaining decision in their language. Only on request, export `diagnostic report KEY --summary --output report.md`; review before sharing. A full local report may contain private data.
