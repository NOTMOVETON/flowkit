---
name: implement
description: Clarify the conditions for starting and coordinate the assigned delivery, selected checks, and acceptance
---

# See the assigned delivery through to completion

## Before the first run

Check the rules with `processes PROJECT deliver`. Find your work item with `work overview PROJECT` and open it with `work show PROJECT WORK`. When resuming, pick up the recorded decisions, exact result revisions, and unfinished assignments. Identify the next unfinished step for that revision. Do not start over.

Gather the conditions from the request, the assignment, and the local instructions:

- **What to do:** `basis` is the exact agreed basis for this change; `scope` is the verifiable outcome, its boundaries, and exclusions. An accepted criterion or the applicable materials are enough; you do not need a full set of notes. If project documentation needs to change, verify that this is authorized separately.
- **Where to work and what is allowed:** `checkout` identifies the working copy and base revision; `authority` identifies authorized actions and participants. Access to code alone does not authorize edits, publication, or deployment.
- **Whom to launch:** the model and reasoning level for each role in use. One choice can cover multiple roles. Make sure the environment can launch them with those settings.
- **How to finish:** whether another worker must review the result (`independent_review`) and whether human acceptance is required (`review_required`). If acceptance is required, clarify who accepts the result. With `deliver.review_required: true`, human acceptance is already mandatory. The worker's own checks are always required.

For a new run, start with the project defaults and override only parameters explicitly set in the request or `inputs.run.data`: `models` by role, `independent_review`, and `review_required`. `false` is a choice, not a missing value. A one-off answer does not change the project settings. When resuming, do not replace agreed choices with new settings. Do not override mandatory rules or silently substitute another model when the selected one is unavailable.

**Ask once before assigning work.** Find out everything you can yourself. In one message, raise only remaining gaps and conflicts, offer options, and wait for an answer. For example: “Which models and reasoning levels should we use for preparation and execution? Do you want an independent review? If so, should it use the same model?” If independent review is declined, do not ask for a reviewer model. If everything is known, start without asking for confirmation.

Record the agreed choices and the next step in the lead's work item. For a new assignment use `work create` and `work start`; to update it use `work update PROJECT WORK --revision N --situation TEXT`. Do not lose parameters when updating. Split work only along independently verifiable outcomes. Do not create a separate work item for a clarification that can be resolved in the current one, and do not duplicate materials that are already usable. Dependent work must wait for its basis; do not allow two writers on the same path. Link the work to an existing `ship` item if there is one.

When resuming, distinguish what has been accepted, what is waiting for a response, and what has not yet been assigned. For example, if the plan is ready and review found a defect, the next step is to return to execution with the specific finding, not to prepare the whole slice again. If two slices touch the same file, schedule them at different times or agree on new boundaries. Giving the assignments different names is not enough.

## Assign the work yourself and collect the results

1. Use `implement.discuss` only for an open product question. Pass the basis and permission to clarify, not permission to change code. Do not start dependent execution before the owner decides.
2. In `implement.prepare`, include both agreed flags in `authority`. Obtain the exact revisions of `task` and the separate `plan`. Check the base snapshot, criteria, exclusions, and both flags against the selected conditions. Send any discrepancy back to preparation.
3. In `implement.execute`, pass those revisions and the checkout. Obtain an `implementation-result` tied to the base and verified revisions (or a reproducible diff), with the worker's own checks and their limitations. For each criterion, check that the verification produces the needed observation on that snapshot. Do not accept a promise to check in place of a result.
4. **Only when `independent_review: true`**, assign `implement.review` to a different worker, not the author of the implementation result. Pass the exact revision in `implementation-result`, the task, the plan, and a way to reproduce the snapshot. Obtain a `review-result` with observations, deviations, and limits on what can be concluded. When the flag is `false`, skip this step: do not assign a reviewer, create a review result, or wait for one.

Before launching a role, consult `skill brief PROJECT PATH` and `skill view PROJECT PATH contract`. Create a child work item with `--parent WORK --input-file FILE`: `assignment.skill` is the full path, `inputs` contains the necessary values, and `result` and `return` specify the result requirements and recipient. Pass `basis`, `scope`, and `authority` to each role; add only the needed `checkout`, `task`, `plan`, `implementation-result`, and, for returned work, the relevant finding. Limit authority to what the role needs.

Use your environment to launch an actual worker with the agreed model and wait for the response. Give the worker the project address, assignment ID, and parent session key. The worker opens a session with `--parent` and reads `work instructions PROJECT WORK --session KEY`, not the conversation history. The CLI does not launch anyone itself. Do not do the workers' jobs yourself. If launch is impossible, record the blocker and name the unfinished step. Issuing an assignment is not the same as carrying it out.

Whenever a result comes back, decide whether it is sufficient for the next role: do the revisions match, does the evidence address the criterion, and what information is missing? For example, “the checks passed” does not tell a reviewer how to reproduce a lost response and retry the request. Ask the worker for the missing observation or a way to reconstruct the snapshot; do not fill the gap with a guess or pass it along as confirmation.

## Corrections and acceptance

Return a defect to the worker with the exact implementation result revision, the violated criterion, and how to reproduce it. For example, if a draft without an ISBN could be published, send the slice back to execution. If it is unclear which records count as drafts, send the criterion back to preparation. Take product or authority questions back to the owner. A corrected revision needs fresh checks by the worker and, if independent review was selected, a new review result. Do not repeat a completed assignment with the same result; create a new assignment when the input changes.

When `review_required: true`, present the authorized human with the exact implementation result revision, the verified snapshot, evidence for the criteria, limitations, and the review result if it was required. Keep the work `in_progress` until there is an explicit decision on that revision. Record who made the decision, their role, the exact revision, any caveats, and the message or a verifiable link. Do not carry approval forward from an earlier revision.

Before closing, distinguish three outcomes: the criterion was not met, there is not yet enough evidence to judge it, or it was confirmed on the submitted revision. In the first case, return the work because of the defect. In the second, identify a source for the missing evidence or obtain a decision on how to proceed. In the third, move to the next selected completion condition. Agreement on how to approach a fix does not count as acceptance of a specific result.

Make sure the child assignments are complete. Close the root work item with the exact result after all required checks and decisions. Check the linked `ship` item without duplicating its computed status. Report what was done, which checks passed, and which were not run. Acceptance does not mean deployment.
