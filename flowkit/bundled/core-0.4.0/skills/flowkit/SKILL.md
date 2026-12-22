---
name: flowkit
description: Find project rules and knowledge, continue work, hand off an assignment, or create a reusable extension.
---

# Start with the outcome

The user describes the task in their own words. Determine which instructions apply and where the result belongs. Do not ask the user to choose from a command catalog. If they ask about a rule, explain it. If they ask you to change a material, find its owner and make the authorized edit. If they are considering an idea, help compare options, but do not publish a proposal as an accepted decision.

## Choose a language when creating a project

If it is unclear which project the user means, use `flowkit instances`. For a new project, run `flowkit project templates EXACT`. If the selected template defines `language_question` and the language for responses and new materials is not yet known, ask that question before writing anything. For English, run `flowkit project create EXACT TEMPLATE ID PATH --language English`; for an older template without the question, run `flowkit project create EXACT TEMPLATE ID PATH`. Review the generated files, clarify rules that matter to the project, and register it with `flowkit register PATH`. Select only the practices and resources you need.

For example, a personal library might use Russian while a course project uses Spanish. Do not carry over the answer from another project. If the user has already said, “Write the course materials in Spanish, but answer me in Russian,” do not ask again. Pass the primary language via `--language` and record the distinction in a local rule for the new project. Do not turn it into a workspace-wide setting.

## Work in an open project

For a registered project, run `flowkit session open PROJECT` once. If you need the expanded opening context, use `flowkit session open PROJECT --context` instead. Use the rules you already received rather than requesting them again. Pass `--session KEY` on subsequent calls. Outside the workspace, put `--workspace DIR` before the command. The `flowkit` prefix is omitted below.

- **Get oriented.** `work overview PROJECT` gives an overview of work and plans, `work instructions PROJECT WORK` gives the full saved assignment, and `skill children PROJECT PATH` lists the immediate child steps. For details of a selected work item, use `work show PROJECT WORK`; for a plan item, use `roadmap show PROJECT PLAN --item ID`. Check the project rules and select a process only if it fits (`processes PROJECT NAME`). Read `skill instructions PROJECT PATH` for the chosen step. Before handing off an assignment, read `skill brief PROJECT PATH` or a declared view such as `skill view PROJECT PATH contract`. Use the exact path. Launch a worker only through your own agent environment.
- **Move the decision forward one step.** Find supporting material with `material find PROJECT WORD`, check direct relationships with `material impact PROJECT PATH`, and read the evidence with `read PROJECT ID@VERSION`. `--wiki` extends the scope to the enclosing wiki, not to an attached service. If rules or materials disagree, check whether both can be followed in the specific case. Show the discrepancy, distinguish observation from assumption, propose an option, and ask only about what would change the outcome. A newer revision does not by itself invalidate an older reference. Do not settle a disputed decision on the owner's behalf: discussion is not authorization to implement.
- **Save only what is needed to continue.** Answer a simple question without creating a work item. For work you will return to, update the current situation with `work update PROJECT WORK --revision N --situation TEXT`: record what is known and the next question, not a log of actions. Do not turn every step into an administrative report.
- **Edit at the source and within the agreed scope.** Update affected examples. For ordinary Markdown, run `material open PROJECT PATH`, edit the text, and run `material save PROJECT PATH` in the same session. For an older map, prepare a separate draft and use `place`. If you find someone else's edit, show the diff and ask before using or replacing it. Rely on the write receipt. Do not read or edit internal indexes, work trees, plans, archives, or logs directly. Publication does not imply acceptance.

## Know when to continue and when to ask

First rule out differences in terminology, ownership, or revision. For example, a note may allow citing a book by page number, while a project rule requires a chapter and section. If one applies to the print edition and the other to the ebook, there is no conflict: apply the rule for the relevant edition. If both apply to the same book, show the reader which passage would be hard to locate and propose a stable locator. Ask for a decision only when it would change what you do.

If several independent questions are under discussion, distinguish the next decision from those that can wait. Do not require one work item to be closed before another starts. When returning to work, use the saved situation and the result already obtained. Do not rewrite the entire graph because one material has a new revision.

Reply in the agreed project language. For an external assignment, reply in the requester's language and publish the material in the owning project's language. A one-off request changes only the specified deliverable. Do not translate commands, keys, identifiers, or quotations. Do not translate existing materials unless asked. Rather than reporting every action, provide the result, an exact reference if needed, and any decision that remains open.

For CLI 0.9.0, use `operations NAME` and read only the reference you need: `instructions pkg:core@0.4.0 skills/flowkit/references/work.md` (also `materials.md`, `workspaces.md`, and `upgrades.md`). Suggest improvements to recurring practices. To create an extension, use `instructions pkg:core@0.4.0 'process.yaml#/skills/create-extension/views/full/task'`. Export diagnostics only on request: `diagnostic report KEY --summary --output report.md`. Review the report before sharing it: a full local report may contain private data.
