# What does the system guarantee when …?

State the obligation in one sentence: under what condition, who must do what, and what result will the recipient see? Specify who and which operation the guarantee applies to.

## Successful outcome

Give the smallest valid input and the observable result. For a technical interface, keep the exact names, formats, and values. For a user-facing rule, describe the available action and its consequences without relying on how the code is organized.

## Rejection and retry

Change the relevant condition that separates success from rejection. How can the recipient tell rejection from success? What data stays unchanged? What can be safely retried?

## How to detect a violation

Describe an observation that would disprove the guarantee. For example, a rejection message alone is not enough: if the card then appears in the shared catalog, the publication restriction was violated. Link the rule to the scenario without copying the entire contract into it.
