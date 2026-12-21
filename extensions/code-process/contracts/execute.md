# Assignment for execution

`task` and `plan` are exact versions; `checkout` identifies the authorized checkout and starting revision. All three inputs are required for standalone `execute`; the conditions and authorization must be available in the task or provided separately. Here is an example `assignment` for a handoff from the lead (the IDs, path, and revision are placeholders):

```yaml
assignment:
  skill: implement.execute
  inputs:
    basis: {material: {instance: cards, ref: 'CONTRACT_ID@2'}}
    scope: {text: 'Allow saving a draft without an ISBN and prevent publishing it; do not change imports.'}
    authority: {text: 'Editing and self-checking in the test checkout are authorized. Deployment is not authorized.'}
    task: {material: {instance: cards, ref: 'TASK_ID@1'}}
    plan: {material: {instance: cards, ref: 'PLAN_ID@1'}}
    checkout: {text: '/test/cards, BASE_COMMIT; this checkout only.'}
  result: 'Implementation result with the exact snapshot, evidence for the criteria, and limitations.'
  return: 'Record the exact version of the implementation result in your work item and return it to the coordinator; do not request acceptance.'
```

Save `code-process.implementation-result@0.7.3` in the `implementation-results` role (`work/implementation-results`). Example result: “`IMPLEMENTATION_RESULT_ID@2`, snapshot `FIX_COMMIT` based on `BASE_COMMIT`: saving a card without an ISBN left its status as draft; attempting to publish it was rejected and its status did not change. The commands and observations for both criteria are recorded. Imports were not changed and were not checked separately.” On handoff, provide the exact version of the implementation result and a reproducible finding, with a reference to `review-result` if available. Do not change the task to fit a defect.
