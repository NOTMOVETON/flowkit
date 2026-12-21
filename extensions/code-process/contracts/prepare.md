# Assignment for preparation

Provide the exact version of an agreed basis sufficient for the task, the result and exclusions, the authorization, and the specific checkout. Do not require a complete set of project notes. In `authority`, specify both agreed flags even if their values are `false`. The example below includes review and acceptance. For a standalone step, choose `prepare` and explicitly specify the verification and acceptance conditions. The IDs, path, and revision are placeholders.

```yaml
assignment:
  skill: implement.prepare
  inputs:
    basis: {material: {instance: cards, ref: 'CONTRACT_ID@2'}}
    scope: {text: 'Allow saving drafts without an ISBN and prevent publication without an ISBN. Imports are outside this slice.'}
    authority: {text: 'Inspect the test checkout and publish the task and plan; do not change code. independent_review: true, review_required: true; the owner handles acceptance.'}
    checkout: {text: '/test/cards, BASE_COMMIT; this checkout only.'}
  result: 'Two exact references: the task with acceptance conditions and a separate plan with checks for both outcomes.'
  return: 'Save the exact versions in your work item and notify the coordinator; if there is a conflict, identify the missing decision.'
```

Example result: “Task `TASK_ID@1`, plan `PLAN_ID@1`, starting revision `BASE_COMMIT`. Checks for the criteria: save a card without an ISBN and observe draft status; try to publish it and observe rejection with no change of status. Imports are outside this slice. Both the review and acceptance flags are `true`.” If the rules conflict, for example if there is no agreement on what counts as a draft, send the question back to the coordinator before handing off to execution.
