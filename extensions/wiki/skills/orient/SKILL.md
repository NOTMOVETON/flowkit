---
name: orient
description: Find the answer, applicable rules, and next step in the tree
---

1. Determine which project needs the answer. Match the question to the IDs and purposes from `flowkit instances`. Follow the registered `parent` links, not the directory layout. If several projects fit and the choice affects the answer, explain the difference briefly and ask which one to use. Do not search the whole workspace blindly.
2. For a question about wiki knowledge, run `flowkit material find PROJECT 'SEARCH TERM'`. If the local answer is incomplete or you need a shared source, repeat the search with `--wiki`, even when the project has no map. Open the published revision with `flowkit read PROJECT ID@VERSION` (use `--wiki` for a result owned by another project in the shared tree). Do not treat unsaved edits as published. If the question is about what is required, read `flowkit context PROJECT` or the known view for the rule. A note with similar wording is not a substitute for the rule.
3. Return the answer with its exact source: owner, path, and `ID@VERSION` for a material, or project and view for guidance. If sources disagree, show what each supports and where it applies. If you cannot choose an answer without the owner, give the owner a specific question to resolve. If the search is exhausted, name the missing source or give one next step. Keep the ancestor qualifier in `flowkit skill brief PROJECT SKILL`. Do not create or change anything while looking for an answer.

**Example and check.** Someone in `books` asks whether a draft needs an ISBN. Search for `ISBN` locally and in the shared wiki. If the exact revision of the `library` note only says “A published record must have an ISBN,” answer: “Yes for publication; this revision does not set a rule for drafts.” Verify the owner in the search results and check the wording with `read`.
