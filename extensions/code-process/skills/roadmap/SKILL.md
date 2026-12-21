---
name: roadmap
description: Order open questions and independently verifiable delivery slices
---

# Keep sequencing separate from readiness

Read the current plan and related work items. Put questions with a clear discussion outcome in `talk`; put slices with an agreed basis and an independently verifiable result in `ship`. Recommend the next ready item if its outcome unblocks an agreed result or tests an important assumption early. If it is blocked, propose an independent, ready step without silently changing priorities. When reordering items, preserve their IDs and links to work: the plan order does not change the agreed assignment or anyone's authority.

For each upcoming item, ask: What outcome will we see? What is needed before starting? How will we know the item is done? “Improve retries” answers none of these. If retry behavior is undecided, raise the question in `talk`. If the rule is agreed, describe the observable outcome in `ship` and link it to its basis. If the question came up in work already underway, use that work item's existing link. A new item is for a standalone outcome, not a duplicate status entry.

For each dependency, name the specific result from the preceding item without which the next item cannot be carried out or verified. For example, help text can be revised independently of implementing the return of the original record number; the implementation itself must wait for an agreed retry rule. If a connection is only a preferred order, do not record it as a blocker.

Propose an order, explain why, and offer an alternative. For example, while the owner decides whether a retry should return the original number, the help text can be revised independently if it does not promise a particular retry outcome. If it does, that work must also wait for the decision. When reordering would change an agreed priority, give the owner both options, the cost of waiting, and your recommendation. Do not turn a proposal into an assignment.

When authorized to write, update only the relevant plan, using its current revision. After a conflict, reread the changes and preserve other people's links; do not retry the write against the old snapshot. Before closing an item, compare the promised outcome with the recorded work result. If a decision, basis, or authority is missing, identify the blocker and the next permitted step rather than declaring the item ready.
