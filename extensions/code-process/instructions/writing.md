# How to maintain project documentation

Write for the next person or agent who needs to make a specific decision. The title should help them choose the right note, the first paragraph should give them the answer, and the example should show where the rule stops applying. Remove template prompts, empty sections, and internal comments. Do not put the discussion history in the document.

## Find where the claim belongs

First look for an existing answer using the question and its synonyms. If the meaning of an existing rule is changing, revise the material that defines it. Create a separate note for a standalone question that readers can reach from where it comes up. Do not repeat the same definition in every document.

| Reader's question | Where to find the answer |
|---|---|
| How does a draft differ from a published card? | Concept: the defining distinction and a close counterexample. |
| What will the author see if they try to publish a draft? | Scenario: initial state, action, result, and what happens after a rejection. |
| What must publication guarantee? | Contract: the condition, the obligation, and an observable sign of a violation. |
| Who is responsible for validation and keeps the state? | Architecture: the responsibility boundary and how data is passed across it. |
| Why validate at publication rather than at data entry? | Decision: the alternatives, the basis for the choice, and its cost. |

Do not create all five kinds of material by default. If only an error message changed, find the places that promise its exact wording. If the rejection condition changed, trace the guarantee, the scenario, the example, and the dependent decisions. If an affected area is outside the assignment, point it out, but do not change it without authorization.

## Make the rule unambiguous

Poor: “The editor handles incomplete data correctly.” Better: “The author can save a draft without an ISBN. If they try to publish without an ISBN, the editor shows which field is missing; the card remains a draft.” This makes clear what is allowed, where the boundary lies, and what state must not be lost.

Do not mix up a promise, an observation, and a hypothesis. If the application currently loses the draft, describe the discrepancy in the work item or the verification result. Do not change the contract to match the defect. If two requirements that both apply are incompatible, bring one example that distinguishes them to the decision-maker.

## Link materials without duplicating them

Put a clear link next to the claim. For a new note, choose the role and exact type using `placement context PROJECT --role ROLE --type TYPE`. For a contract, set `attributes.level`: `semantic` for a promise to a participant, `technical` for an interface. Link the example to the exact guarantee using `core.illustrates@0.3.0`. Use `core.based_on@0.3.0` only for an actual basis, not as a substitute for any link. When supplying `relations`, retain the existing relations that are still needed: the entire list is replaced.

Use plain Markdown in the project language. Do not translate technical keys, quotations, or commands just to make them look consistent. Do not add a header to a file with a separate index. Do not change exact historical references merely because there is a new version. After saving, use the receipt you received. In your response, explain what changed in meaning, not how the storage works.
