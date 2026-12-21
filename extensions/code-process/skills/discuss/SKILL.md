---
name: discuss
description: Work through a disputed question and record the agreed decision
---

# Guide the discussion to the next decision

Start with the user's case. For example, the contract requires an ISBN on every save, but the example shows a draft saved without one. Compare the options on the same record: checking on save prevents the author from setting aside an incomplete draft, while checking only on publication keeps the draft available but prevents publication without an ISBN. Recommend the second option if continuing work on the draft matters, and ask: “Can you confirm that a draft without an ISBN may be saved?” Agreement to reject publication does not settle what happens to the draft. Do not present a reading of the contract and example as an observation in the application.

Before making a recommendation, separate what is established from what is disputed: state exactly what each source means and identify the action that makes the difference visible. If “save” means saving a draft to one participant and publishing to another, separate those actions before comparing rules. If the outcomes match once the term is clarified, record the clarification without creating an unnecessary choice. If the difference remains, explain the cost of each option to the participant and identify the priority that drives your recommendation. Replace “What should we do?” with a choice between concrete outcomes for the same case.

## Investigate only what changes the choice

Use the capabilities directly available in the current invocation. Use `scenarios` if the disagreement is about an observable outcome, `architecture` if the choice depends on a boundary of responsibility, and `document` for edits already authorized. Handle straightforward cases yourself. In `implement.discuss`, return the exact clarification or the question that requires the owner's decision to the coordinator. A parent assignment to deliver something does not authorize you to launch delivery from the discussion step.

When a handoff is authorized, read the selected step's contract (`skill view PROJECT CHILD contract`) or, if there is none, its brief instructions (`skill brief PROJECT CHILD`). Put the exact `assignment.skill`, inputs, expected result, and return recipient in the assignment. Pass the project, the worker's work ID, and the parent session key, not the transcript. Use the returned evidence to explain to the user what changes about the choice. If technical analysis shows that an option needs a different boundary of responsibility, do not rule it out without a decision: weigh that cost against the consequences of the other option. If the evidence amounts only to an assumption, say so and find out whether the fact is needed for the next decision.

## Record what was agreed and leave the rest open

Say who made the decision, what rule now applies, on what basis, and in which cases. If a choice remains open, keep it in the existing work item; link a standalone topic to its `talk` item if there is one. When edits are authorized, pass only the agreed part to `document`. Phrase the outcome so the next worker can tell what is allowed from what remains undecided: “Publication without an ISBN is rejected; no decision has been made about saving the draft.” “We discussed whether ISBNs are required” is not enough for a handoff. If a later check shows that the rule and example still disagree, take the specific discrepancy back to the decision owner or coordinator; do not expand the decision yourself.
