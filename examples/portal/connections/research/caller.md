# Research in Portal

Delegate research from `slate-discuss` to a subagent. Use `gpt-6.2-sol` with `low` reasoning for a simple question or `medium` for a complex comparison of sources. Use `medium` as the upper limit.

Provide a focused question, exact materials, and scope. `bind.destination` supplies the destination from the Portal layout role `research_reports`. `bind.report_format` supplies the contents of `templates/research-report.md`. Use the supplied bindings directly.

Register the child run on the discussion and record why it is waiting. When the report arrives, verify the evidence, limitations, and exact reference, then resume the corresponding discussion step. Architecture review reports missing evidence to its parent. The `slate-discuss` skill calls research.
