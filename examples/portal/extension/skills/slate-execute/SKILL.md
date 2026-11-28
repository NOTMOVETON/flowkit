---
name: slate-execute
description: Executes the agreed plan and records the actual result. Use it once the scope, requirements, and checks are ready.
---

# Execution

## Input

Provide `context` with the agreed `plan`, `spec`, `checks`, scope, and exact input versions.

## Procedure

Execute the plan within the agreed scope. Run relevant checks and record actual outcomes, explicitly marking any unperformed check.

Save the `result` with changes, evidence, and limitations. If requirements changed, give preparation a concrete reason to revisit them. If you find a defect, fix it and repeat the affected checks.

Follow the shared state and continuation rules supplied in the FlowKit context.

## Result

Return Markdown with the actual result and checks or the blocking question. For example, a retry creates no second object and the network interruption check remains pending.
