# Create a note

Select the intended collection. Search for a note answering the same question and read the matching editions. If one already covers the question, return its exact reference or use `core.update-note` when the task calls for a revision.

Write one focused Markdown answer with enough context for another reader to understand it. Distinguish observations, conclusions and unresolved questions. Record links to evidence or related materials using exact definitions and targets. The note body can contain readable citations as well. If a domain type is needed, obtain its declared contract and applicable project instructions.

Generate a lowercase UUID once for a new note. Call `notes.save` with `instance`, `id`, `body` and `expected_version: 0`. Supply `relations` when applicable. The default type is `core.note@0.3.9`. Set `human_accepted: true` only after a person explicitly approves this exact edition.

On success, return the collection address and exact `ref` from the receipt. Keep the same ID and save arguments if the reply was lost. Report a failure or reconcile a conflict before claiming the note was published.
