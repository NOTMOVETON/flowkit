---
name: review
description: Review the exact revision of the implementation result and keep the review separate from the human decision
---

# Assess a specific revision; do not accept it on a human's behalf

Take the exact revision from the `implementation-result` input. Check the slice ID and the revisions of the task, plan, and verified source code. Reproduce the supplied snapshot in an authorized environment. Do not review a moving branch instead, and do not fix the implementation result yourself. Check both Boolean fields against the assignment, profile, and local rules.

When `independent_review: true`, the snapshot is checked by another worker, not by the author of the implementation result. Repeat the checks for the material criteria. For each, state the conditions, command or inspection method, your own observation, and your conclusion; distinguish these from the evidence you received. Do not mark an unavailable check as passing. Save the review result (`code-process.review-result@0.7.3`) in the `review-results` role (`work/review-results`). Tie each finding to the exact revision, criterion, location, reproduction method, and consequence. For example, if the publish button changes the status of a draft without an ISBN on the supplied snapshot, that is a defect: send it back to execution. If it is unclear which records count as drafts, send the criterion back to preparation. If there is no test data, say what conclusion you cannot draw and who needs to provide the data.

Start with the criterion most likely to be mistaken for satisfied. For example, getting the original number after a retry does not prove that no second record was created. Compare the state before and after the retry if it is available. If the data source is unavailable in this environment, note that the number was confirmed but the absence of a duplicate was not. Distinguish a defect (an observation contradicts an agreed criterion), an evidence gap (an observation is insufficient), and a finding outside the slice. Do not turn the last one into a new acceptance condition. When returning a finding, describe what observation would resolve it; do not prescribe a fix unless necessary.

In `implement.review`, return the exact `review-result` revision to the coordinator. Returning the review result completes your assignment, not delivery. Do not request human acceptance or close the parent work item. When `independent_review: false`, do not create a separate review result.

For a standalone step with `review_required: true`, present the authorized human with the exact implementation result revision, the verified revision, evidence for the criteria, limitations, and the review result if it was required. Keep the work `in_progress` until an explicit decision is made. Approval of revision 2 received after revision 3 appeared applies only to revision 2; submit the new revision again. Record who made the decision and in what capacity, which revision it concerned, and any caveats; save the message or a verifiable link. Do not add a human gate when acceptance is not mandatory.

If the promise changes, send the slice back to preparation with the new basis and plan. Do not close the work if conditions conflict or if required independence or authorization is missing. Resume from the exact result revision and the finding or decision that applies to it; do not duplicate records. Once the conditions are met, record the outcome in the work item and update the linked `ship` item separately.
