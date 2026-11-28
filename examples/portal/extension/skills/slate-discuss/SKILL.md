---
name: slate-discuss
description: Discusses scenarios and contracts and records agreed decisions. Use it to define behavior, scope, or options, or to resolve an open question before implementation.
---

# Discussion

## Input

Provide the required `question` and `context`. Supply the question explicitly for direct calls. When selecting current work or a roadmap item, extract the question from the task material and include it in the input. Include known scenarios, constraints, materials, and decisions. Optionally provide `roadmap` with a discussion plan or item. Include `steps` only if the item defines them.

## Procedure

Describe who acts, under what conditions, what they observe, and what outcome they expect. Clarify the contract, scope, and errors, and compare options using those scenarios.

Use `extract-concepts` for unclear terminology and `review-architecture` to check boundaries and dependencies. If evidence is missing, use the connected research workflow when available. Only `slate-discuss` can call research. `review-architecture` reports gaps to the parent, and the discussion registers research while preserving the current step, such as `architecture`. Pass a focused question and exact inputs, wait for the result, and verify its evidence and limitations.

Record the agreed choice, consequences, and affected materials when a proposal is accepted. If a response is pending, save the question and continuation. Finish only the discussion. The related implementation follows its own lifecycle.

Follow the shared state and continuation rules supplied in the FlowKit context.

## Result

Return Markdown with scenarios and the contract, options, an agreed decision or remaining question, exact references, and the next action. For example, retrying delivery with the same key was agreed and key retention is still open.
