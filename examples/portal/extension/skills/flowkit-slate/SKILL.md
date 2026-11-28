---
name: flowkit-slate
description: Selects and resumes Slate work using the objective and actual state. Use it to start or resume discussion or implementation, or to select the next roadmap item.
---

# Slate routing

## Input

Provide the required `goal` with the objective and work identifier if available. Optionally provide `materials` with exact source versions.

## Procedure

Use `roadmap.context` with `instance` and `entry` to read actual work and the selected item. Use `resume` to continue existing work and `next` to select the next unclaimed item. When several work items exist, supply `work`. Load `slate-reconcile` and check the actual state. Resume existing work from the reason it stopped. Select new work based on dependencies and the roadmap item's readiness. Use `slate-discuss` for discussion and `slate-implement` for implementation.

For example, “resume the discussion” reads `roadmap.context(instance=portal, entry=slate-discuss, work=discussion-07, mode=resume)`, and “next discussion” reads `roadmap.context(instance=portal, entry=slate-discuss, mode=next)`. Use the pinned task text from the response’s `task_material` directly.

Pass the question or context and exact references. Bindings give `discussion_plan` to discussion and `implementation_plan` to implementation. Read intent from the roadmap and actual progress from state. Route preparation, execution, review, and acceptance through the implementation coordinator.

Follow the shared state and continuation rules supplied in the FlowKit context.

## Result

Return Markdown with the completed step, evidence, limitations, references, and next action. For example, a question was selected from a ready `discussion_plan` item and the discussion is waiting for a human response.
