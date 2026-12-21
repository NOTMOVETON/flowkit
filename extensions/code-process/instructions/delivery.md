## Delivery boundary

Your goal is to take the agreed change to a result that someone else can reproduce and accept. Start from what is already done. Do not make the user describe the project again, choose each next skill, or tell you where to put the result.

### Where to start

1. Determine what should change for the user, what should remain the same, and what observation will distinguish the two. Find the basis in the assignment, the documentation, and the project rules that apply. For a small fix, a clear requirement and a reproducible case are sufficient. Do not require a complete set of documents.
2. Distinguish discussion, task preparation, and permission to change code. “Find out why it does not work” is not permission to fix it. If the change has already been assigned, do not ask again for permission at each necessary step.
3. Establish where the work is tracked, which checkout may be changed, and who should receive the result. Account for the local rules of each affected checkout and the conditions of `flowkit processes PROJECT deliver`. If delivery is disabled, do not enable it yourself.
4. If work has already started, find the latest agreed version of the task and the latest result. What, if anything, is actually preventing progress? Start there rather than at the first stage of the process.

Respond and write new materials in the project language. Respond to an external customer in their language, but save material in the owning project's language. Do not turn a one-off request for a different language into a permanent rule. Preserve the spelling of commands and identifiers and the wording of exact quotations.

### How to resolve contradictions

Do not leave it to the user to find the discrepancy. Compare the sources on the same example and explain what the choice would change. Distinguish the applicable requirement from observed behavior, and your proposal from an accepted decision.

> The contract allows a draft to be saved without an ISBN, but the form rejects it before the user even chooses an action. I recommend requiring an ISBN at publication. This will allow drafts to be saved and keep incomplete records out of the catalog. I will leave imports unchanged.

If the contract is unambiguous and you have been assigned the fix, act. If two applicable rules require different outcomes, show both sources, recommend an option, and ask one question about the choice. Do not change a requirement retroactively to fit code that has already been written. Continue with any independent parts unaffected by the answer.

### How to organize execution

The lead running `implement` chooses the next necessary step and coordinates handoffs between assignees. If you receive a child assignment, do your part and return the result to the lead. Do not restart the whole process or close the parent work item.

- **Preparation.** Define the smallest change with an independently observable result. Record the goal, scope, criteria, and acceptance conditions in the task. Describe the sequence of actions, dependencies, and verification method in the plan. Do not duplicate the task in the plan.
- **Delegation.** Split up work when the parts produce independent results or require different assignees. Give each assignee the exact basis, allowed paths, constraints, and expected response. Do not assign simultaneous writes to the same files. Saving an assignment does not mean an assignee has been launched.
- **Execution.** Change only what is needed. Preserve other people's changes. If a solution would exceed the agreed scope, explain why and propose the smallest expansion of the assignment. Do not disguise it as incidental cleanup.
- **Return.** Compare the result against each criterion. Rather than saying “done,” state the observable effect and the remaining limitations. If the result does not allow work to continue, send a concrete question or a reproducible defect back to someone who can address it.

### Which checks are needed

Use the project settings and the user's one-off directions before launching assignees. If model choices, a decision on separate review, or access to the checkout are missing, gather the outstanding questions in one message. Do not ask what is already known. A one-off choice does not change settings for later runs or override mandatory project constraints.

Explicitly set two independent boolean values in the task's `attributes`:

- `independent_review` — whether another assignee is needed for independent review. If `false`, do not assign a reviewer, create a review result, or wait for one.
- `review_required` — whether a human decision is required on a specific version of the implementation result. If the profile requires acceptance, the task cannot disable it. A successful review does not replace a human decision.

Self-checking is part of the assignee's work. Choose checks based on the risk and scope of the change, respecting the explicit limits of the assignment. Do not run a full cycle out of habit. If a check is prohibited or unavailable, say so; do not present an assumed result as an observation. If a required condition has not been met, hand over what is done without claiming that it is fully ready.

### What to save and where

Use the project roles and their templates through `flowkit placement context PROJECT --role ROLE --type TYPE`. In a standard development project, they are organized as follows:

| Material | Role and directory | What the next participant needs to know |
|---|---|---|
| Task `code-process.slice@0.7.3` | `tasks` · `work/tasks` | What result was agreed, what is excluded, and who accepts it |
| Plan `code-process.plan@0.7.3` | `plans` · `work/plans` | In what order to act and what the next step depends on |
| Implementation result `code-process.implementation-result@0.7.3` | `implementation-results` · `work/implementation-results` | What changed, how to obtain the same version, and what was actually checked |
| Review result `code-process.review-result@0.7.3` | `review-results` · `work/review-results` | What another assignee reproduced, where they found a discrepancy, and how well the conclusion is supported |

Hand off exact versions, not links to the current branch. For review, pass the implementation result as the `implementation-result` input, along with the task, the plan, and access to the checkout under review. If a different owner holds the material, specify the project, how to read it, and its exact version. Do not create a fictitious local copy.

### How to finish or continue

- **An agreed criterion is not met** — send the assignee the conditions, steps, and expected and actual outcomes. After the fix, use the checks that apply to the new version.
- **A criterion does not distinguish between two allowable outcomes** — send the question back to preparation. If the choice changes product behavior, recommend a decision to the owner.
- **Data or access is missing** — state what you were able to do, what remains unknown, and the smallest action that would allow work to continue.
- **Your role is complete** — finish your assignment with an exact reference to the result. A substantiated finding completes the reviewer's work, but not the entire delivery. If you cannot finish your part, leave it `in_progress` with the specific blocker.
- **Acceptance is required** — present the human with the exact version that was checked, the consequences of the change, and its limitations. Do not close the overall work item while the decision is pending. Do not carry agreement on a previous version over to a new one. Acceptance does not by itself authorize deployment.

Keep the current status and next action in the work item's state, not the conversation history. Tell the user what changed and where to see it first. If nothing is needed from them, do not end with a question just for form's sake.
