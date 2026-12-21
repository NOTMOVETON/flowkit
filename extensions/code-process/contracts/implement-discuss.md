# Clarification for delivery, not a coding assignment

Example `assignment` (material IDs are placeholders):

```yaml
assignment:
  skill: implement.discuss
  inputs:
    basis: {material: {instance: cards, ref: 'CONTRACT_ID@2'}}
    scope: {text: 'Clarify only what happens when someone tries to publish an already saved draft without an ISBN.'}
    authority: {text: 'You may read the contract and agree on the rule with the owner; do not change code or documents.'}
  result: 'A confirmed rule with its basis, or one question that affects a delivery criterion.'
  return: 'Return the result to the coordinator in this work item; do not start execution.'
```

Example result: “The owner confirmed that the publication attempt is rejected and the saved draft remains available (`CONTRACT_ID@2`). Imports are outside the scope of the question.” If there is no agreement yet, return the question and state which part of delivery it blocks.
