---
name: slate-review
description: Checks the actual result against requirements and verification criteria. Use it when implementation is ready for review or a finding has been addressed.
---

# Review

## Input

Provide `context` with exact versions of `spec`, `checks`, and `result`, plus required source materials.

## Procedure

Verify conformance to scenarios, the contract, and constraints. Check that the result and evidence are complete. Distinguish confirmed defects from questions and assumptions.

For each finding, give the location, expected behavior, observed discrepancy, and required check. Return an incomplete result to execution and a disputed requirement for clarification. Recheck affected behavior after a fix.

Follow the shared state and continuation rules supplied in the FlowKit context.

## Result

Return Markdown with findings, evidence, readiness for acceptance, and exact references. For example, repeat delivery was verified and recovery after a disconnection needs a fix.
