---
name: slate-implement
description: Coordinates preparation, execution, review, and acceptance for an implementation slice. Use it to implement an agreed change or resume existing implementation.
---

# Implement a slice

## Input

Provide the required `context` with the selected slice, objective, scenarios or contract, materials, decisions, and actual state. Optionally provide `roadmap` with the implementation plan or selected item.

## Procedure

Determine the current stage from the facts and the reason work stopped. Use `slate-prepare` to agree on scope, plan, and checks, `slate-execute` to perform the work, `slate-review` to verify the result, and `slate-accept` for the human decision.

Repeat a completed stage only when there is a concrete reason. Route defects to execution and incorrect requirements to preparation or discussion. Obtain any missing evidence. Repeat affected checks after a fix. Require a complete result and confirmed review before acceptance.

Record the stage and reason for waiting. Review and accept the parent independently of child completion.

Follow the shared state and continuation rules supplied in the FlowKit context.

## Result

Return Markdown with the current stage’s result, exact versions, and next action. For example, the fix is in place and affected checks passed, so send it for another review.
