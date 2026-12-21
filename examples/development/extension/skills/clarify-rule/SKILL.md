---
name: clarify-rule
description: Finds a contradiction between a rule and an example and prepares a question for the decision owner
---

Start with the action that needs to be allowed or prohibited. Distinguish saving for the author from publishing for the reader. If the text just says “create a card,” determine which of the two actions the example shows. Do not decide what to allow at publication based on a single example of saving.

1. Find local materials with `flowkit material find INSTANCE QUERY`, then check direct relations with `flowkit material impact INSTANCE PATH`. Read only the revisions you need: `flowkit read INSTANCE ID@VERSION`. Do not assume the current revision is the exact target of an older relation. If the target is unavailable, state what is missing instead of guessing what it said.
2. Compare the exact wording and conditions: who acts, in what state, what is allowed, and what outcome is expected. Cite both sources with their revisions. If you find an external edit, show the diff, ask how to handle it, and preserve both versions. Do not rely on unapproved text.
3. Propose one rule, check it against a typical case and an edge case, and name the affected materials. Ask only the question that must be answered before work can continue. Do not publish an edit before a decision or proceed to implementation afterward without a separate assignment.
