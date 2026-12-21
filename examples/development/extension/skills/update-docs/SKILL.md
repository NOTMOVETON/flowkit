---
name: update-docs
description: Aligns and publishes targeted edits to a contract, example, or guide
---

Start with the original case and state what answer the reader should find after the edit. For a draft without an ISBN, for example, explain what can be saved, when the field becomes required, and what remains after publication is rejected. Do not change import rules or other unrelated conditions along the way.

1. Separate authorized changes from consequences you discover. Update the documentation in Russian as part of the same work that changes the rule: state a verifiable condition in the contract, show its outcome in the example, and give the reader steps and an expected result in the guide. Edit only affected materials. Do not present a proposal as verified application behavior. If the assignment is to update the guide based on actual behavior, reproduce the reader's steps and stop if you cannot confirm the behavior.
2. Check the source revisions and linked examples. These projects use map format 2. Before editing, run `flowkit material open INSTANCE PATH --session KEY`. If there is an external edit, show the diff and ask how to handle it. Otherwise, edit the Markdown in place and run `flowkit material save INSTANCE PATH --session KEY`. Do not edit the map or archive. If there is a conflict, preserve both sides until it is resolved.
3. When an example illustrates the new rule, use the exact reference returned when saving the contract. Pass the updated `relations` list through `--metadata-file` when saving the example. Do not change other references merely because there is a new revision. Check that the rule and example agree. Record the resulting references and the cases you checked in the work record. Do not reread a material just to confirm its revision number.
