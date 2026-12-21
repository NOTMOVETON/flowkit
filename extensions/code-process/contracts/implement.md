# Assignment for the delivery lead

For the entire implementation, provide `basis`, `scope`, and `authority`. An agreed basis sufficient to carry out and verify the assignment is enough. For a single step, choose that step's own skill; do not start delivery just to answer a question. Specify the checkout and starting revision if known. Example for `work create --input-file FILE` (replace the placeholder IDs, path, and revision):

```yaml
title: Allow drafts without an ISBN
current_state: The contract is agreed and implementation is authorized.
assignment:
  skill: implement
  inputs:
    basis: {material: {instance: cards, ref: 'CONTRACT_ID@2'}}
    scope: {text: 'Save drafts without an ISBN; reject publication without an ISBN. Do not change imports.'}
    authority: {text: 'The owner authorized preparation, editing, and verification in the cards test checkout. Deployment is not authorized. The owner decides whether to accept the exact version of the implementation result.'}
    checkout: {text: '/test/cards, BASE_COMMIT; this checkout only.'}
    run:
      data:
        models: {prepare: 'Sol 6.2 medium', execute: 'Sol 6.2 low'}
        independent_review: false
  result: 'The exact version of the implementation result with evidence for both criteria and the required decision from the owner.'
  return: 'To the owner: exact versions, criteria, and outcomes, or the specific step that is blocked. Record the outcome in the work item.'
```

`run` is optional. You can provide some of its values or state them in the request. `models` sets the models and reasoning levels for the roles used (`discuss`, `prepare`, `execute`, `review`). `independent_review` controls whether there is a separate reviewer; `review_required` controls whether human acceptance is required. Use boolean values. Choices for this run override only the corresponding defaults, not mandatory rules. The lead asks for any missing choices in one message before launching assignees. The agent environment launches the models, not FlowKit. When resuming, use the saved choices and the exact version of the result; do not repeat completed assignments.

Example result: “Implementation result `IMPLEMENTATION_RESULT_ID@2` at `FIX_COMMIT`: the draft without an ISBN was saved and publication was rejected; commands and observations for both criteria are recorded. Imports were not changed. Separate review was disabled. The version was presented to the owner; their decision is pending, so the work remains `in_progress`. There was no deployment.” If review was selected, include the review result from another assignee for the same version.
