---
name: slate-reconcile
description: Reconciles materials, decisions, and started work before resumption. Use it to recover context, inspect changed inputs, or determine why work stopped.
---

# Reconcile state

## Input

Provide `context` with the objective, material map, started work, related roadmap items, and decisions.

## Procedure

Verify exact input versions, current decisions, dependencies, and why work is waiting. Distinguish planned items, started work, and completed results.

Name the specific discrepancy and affected work. A new decision can send one work item back to discussion or preparation while independent items continue. Mark an expected report as pending and update an input version only after explicit reassessment.

Follow the shared state and continuation rules supplied in the FlowKit context.

## Result

Return Markdown with the agreed continuation, stage, and next action, or the specific discrepancy. For example, a new specification changes a check, so return implementation to preparation.
