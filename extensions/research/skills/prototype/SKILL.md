---
name: prototype
description: Tests a hypothesis with a reproducible experiment in an authorized, isolated environment
---

1. Before running the experiment, record the literal inputs, starting snapshot, value to compare, and conditions that must stay fixed. If the experiment changes the data, start each comparison from the same initial copy. Check that the test setup itself does not introduce the effect under investigation, for example by normalizing the case of the queries before the step being tested. Do not run the experiment if the environment or inputs are outside the authorized scope.
2. Run the smallest experiment that answers the question. Record the available environment and data versions, the exact command or sequence of steps, and the actual output for each input. Compare the value specified in the criterion, not a proxy. If the operation under test returns an error, record the error with its input and explain whether the criterion can still be evaluated. If the environment prevented you from getting an output, identify the blocker and the missing measurement. Do not record this as a negative result.
3. Return the observation to the person who requested the experiment. State what was built into the model, what the run produced, and which conditions the experiment does not cover. Save the material only to a separately agreed destination. An observation does not replace the investigation's conclusion or authorize changes to the product.

**Example and check.** On the snapshot “Orwell → book-1; Wells → book-2”, pass the unchanged queries “ORWELL” and “Orwell” to the Python 3 model. Compare with `name.casefold() == query.casefold()` and record the output for each query. The criterion is met only if both lists equal `['book-1']`. Single-element lists with different IDs are a negative result, not a blocker. Use `origin: model`: the experiment shows the effect of this comparison on this snapshot, not that the application uses it.
