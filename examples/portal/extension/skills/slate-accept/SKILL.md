---
name: slate-accept
description: Presents the result to a human and records explicit acceptance. Use it when the implementation and review are ready for a completion decision.
---

# Acceptance

## Input

Provide `context` with the actual `result`, review, acceptance criteria, limitations, and exact versions.

## Procedure

Present the result, check outcomes, findings, and limitations to the human. Record the explicit decision and its scope. Require an explicit human decision even when the child run succeeded.

If accepted, finish only the corresponding work. If rejected, record the specific reason and the stage to return to. While a decision is pending, keep the work waiting.

Follow the shared state and continuation rules supplied in the FlowKit context.

## Result

Return Markdown with explicit acceptance or the open question and exact references. For example, the human accepted the result with a stated limitation and the corresponding work is complete.
