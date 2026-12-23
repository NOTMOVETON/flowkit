# Update a note

Use `notes.read` with the collection and requested reference. Read the current edition by UUID before changing it, and compare the requested change with that edition and the evidence. Keep the note's original question and identity. Consider a separate, related note when the work answers another question.

Write the complete revised Markdown. Maintain the type and the applicable links. Omitting `relations` retains the previous list. Supply the complete replacement list to change links, or `[]` to remove them. Point to the exact source editions used. Human acceptance is specific to one edition. Record it on the new edition only after explicit human approval.

Call `notes.save` with the existing `instance` and `id`, the revised `body` and the current edition's version as `expected_version`. On a conflicting base, read the current edition, reconcile the change and retry against its version. Preserve earlier published editions.

Return the collection address and exact `ref` from the successful receipt. Assess affected notes using their exact links when the requested correction has consequences for those notes.
