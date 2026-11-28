---
name: flowkit-research
description: Researches a question, gathers sources, and returns a verifiable report.
---

# Full research


## Input

Provide a question in Markdown. Include the objective, exact versions of available sources, and collection boundaries when available. A publication destination is required. Obtain it from the instance, or choose and specify it before publication. Follow the rules of the calling instance.

## Result

Return Markdown with conclusions, evidence, limitations, and the exact `id@revision` reference to the published `research.report`. If you cannot finish, return the reason, what you found, and a concrete next step. Report the work as incomplete.

## Procedure

The flowkit-research worker receives this procedure with the assignment. Clarify the question and the criteria for a sufficient answer. Read the exact versions of the provided sources and gather missing evidence within the assignment's scope. Record provenance, limitations, and relevance to the question. Treat illustrative observations as examples rather than guarantees about a live service.

You may delegate independent collection tasks in parallel. Give each delegate the question, scope, and available sources. Prevent concurrent edits to the same material version. Wait for the necessary results and identify inaccessible sources as gaps. The calling instance sets the model and delegation limits.

Use `skill.context` to invoke the regular `synthesize` skill within the current run. Provide the question and the evidence you have already collected. If a gap affects the conclusion and the source is accessible, return to collection with a specific reason. If further collection is impossible, give a limited answer and describe the gap. Repeat synthesis when new evidence arrives.

Check that available evidence supports every material claim, explain contradictions, and answer the question within the agreed scope. Prepare and register a separate `research.report` using the type instructions from `material.describe`. Verify its exact reference. Return the conclusions, limitations, and reference to the caller. Use `run.finish` to finish only your own run. The caller decides whether the report supports the parent's decision and when to finish the parent.

If you need a human response or must stop, save a `run.checkpoint`. In `note`, include the question, evidence found, reason for stopping, and next action. Use the optional `skill` field to identify the continuation skill. On resumption, reread the context and any new material and pick up from the recorded reason.

## Prototyping

Before synthesis, give `prototype` a testable hypothesis, scope, and an observation criterion. Obtain actual observations and limitations, then pass them with the other materials to the embedded `synthesize` skill. Carry the prototype findings through to synthesis and include the conclusion in the report. If the check is infeasible, record it as unperformed and explain how that limits the conclusion. Complete the rest of the research after prototyping.
