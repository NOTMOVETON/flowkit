# Read a source

1. If the brief names no particular source but asks for the next one, run `flowkit call <instance> next --request-id <key>`. If it names an item of the queue, set its `status=reading`.
2. Read the notes in `known`, so that the summary adds to them.
3. Read the source with the question in mind. Without a question look for the main claim and what it rests on. If you cannot reach the source, stop and say so; do not summarise from memory.
4. Create or update the `source` note: author, date, where to find it, how far it can be trusted.
5. Write the `summary` note, length: {{task.length}}. Quote exact words where the wording matters, with the page or section.
6. Link the two: `flowkit link <instance> <summary> summarises <source>@<edition>`. Pin the edition, because the summary is about the text as it was read.
7. Finish the item: `flowkit set <instance> queue.<name> status=read summary=<id>`.
