---
name: deliver-slice
description: Makes a scoped change to the application and presents verification alongside the documentation
---

Choose the smallest observable change. If the assignment is to allow a draft without an ISBN, do not disable ISBN validation everywhere. Find where publication is enforced and keep its validation in place. If that is impossible without changing a shared rule, show the owner the consequences before expanding the task.

1. Record the chosen process, the revision of the applicable rules, exact source references, allowed paths, and verifiable outcomes in the work record. Check the requirements against the examples and the observed state of the code. If obligations conflict, present both sources and stop until a decision is made. Before editing, check the current `review_required` setting: mandatory review cannot be waived for an individual slice.
2. Make the smallest change and verify typical and edge-case behavior separately. Record the commands and observed outcomes. If documented behavior changes, use `update-docs` to update the contract, example, or guide within the assignment's scope. Report any needed edit outside that scope.
3. Check the diff against the assignment's scope. Record the result, exact document references, and verification evidence in the work record. If review is required, present the exact revision of the implementation result to a human reviewer and do not mark the work accepted until they decide. A passing test and your own assessment do not replace review.
