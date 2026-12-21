# Assignment for review

Provide a specific snapshot; do not ask for a review of the “latest version.” `task`, `plan`, `checkout`, and `implementation-result` are required for both `review` and `implement.review`. The example below shows a handoff to a separate reviewer (the IDs, path, and revision are placeholders).

```yaml
assignment:
  skill: implement.review
  inputs:
    basis: {material: {instance: cards, ref: 'CONTRACT_ID@2'}}
    scope: {text: 'Verify that a draft can be saved and publication is rejected without an ISBN; do not change imports.'}
    authority: {text: 'You may reproduce the checks in the test checkout. Editing the snapshot and deploying are prohibited.'}
    task: {material: {instance: cards, ref: 'TASK_ID@1'}}
    plan: {material: {instance: cards, ref: 'PLAN_ID@1'}}
    checkout: {text: '/test/cards-review, reproduce DEFECT_COMMIT from the implementation result.'}
    implementation-result: {material: {instance: cards, ref: 'IMPLEMENTATION_RESULT_ID@1'}}
  result: 'Review result for this snapshot: your own observations, reproducible deviations, and limitations against the criteria.'
  return: 'Return the exact version of the review result to the coordinator; do not accept the implementation result on behalf of the owner.'
```

Save `code-process.review-result@0.7.3` in the `review-results` role (`work/review-results`). Example result: “`REVIEW_RESULT_ID@1` for `IMPLEMENTATION_RESULT_ID@1`: at `DEFECT_COMMIT`, the card without an ISBN was saved as a draft, but clicking the publish button changed its status to published. The publication criterion was not met. Return it to execution, then check the corrected version.” If you could not reproduce the snapshot, tell the coordinator what specifically prevented it; do not claim that the criteria were met.
