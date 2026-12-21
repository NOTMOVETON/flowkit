### Getting started

Choose the skill that fits the result you need:

- `orient` — find a published answer or determine which rule applies.
- `curate` — record new knowledge or clarify an existing answer.
- `edit-guidance` — change a mandatory rule, not a note about it.
- `review-space` — check where rules, exports, and shared search apply without changing anything.
- `create-instance` — set up an independent node when a note or section is not enough.

`flowkit skill brief INSTANCE SKILL` shows the skill contract. `flowkit session open INSTANCE --skill SKILL` opens a session with the required rules. Do not load other procedures in advance. The `ANCESTOR::` prefix selects the owner of the skill definition, not where to write.

For example, “Is an ISBN required?” is a question for `orient`. If you find a complete answer, return it. If the sources support clarifying a note about drafts, move on to `curate`. If the task is to introduce a new mandatory requirement, use `edit-guidance`.
