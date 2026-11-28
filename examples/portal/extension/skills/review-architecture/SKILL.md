---
name: review-architecture
description: Reviews architectural boundaries and dependencies in scenarios and contracts. Use it to discuss solution design, component responsibilities, or the consequences of a design choice.
---

# Architecture review

## Input

Provide the required `context` with the question, proposed contract, scenarios, and scope. Optionally provide `materials` with exact versions of diagrams, decisions, and implementation.

## Procedure

Trace the scenarios through responsibility boundaries and dependencies. Check data ownership, invariants, errors, recovery, and compatibility. Evaluate alternatives against the discussion objective.

For each risk, identify the scenario, evidence, consequence, and verification method. Distinguish observed discrepancies from assumptions. Propose recommendations and questions and leave the final decision to the discussion.

Follow the shared state and continuation rules supplied in the FlowKit context.

## Result

Return Markdown with architecture findings, alternatives, questions, and exact references. For example, keeping a key only in memory violates the agreed restart scenario.
