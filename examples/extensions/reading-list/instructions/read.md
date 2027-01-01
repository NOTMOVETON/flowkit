# Read a source

## Choose the source

- If the brief has `folder`, the skill has a reading-list instance. When asked for the next item, run `flowkit call <instance> next --request-id <key>`. If it returns `found: false`, ask for a source. If the brief names a queue item, look up its source and set its `status=reading`.
- If `folder` is absent, skip the queue and `next`. Use the link, path or note named in the brief, with the caller’s project as context when given. If asked just for the next item or given only a queue name, ask for a source. In an assignment, use `assignments.problem` for a missing source.

## Read and summarise

1. Read the notes in `known`, so that the summary adds to them.
2. Read the source with the question in mind. Without a question, look for the main claim and what it rests on. If you cannot reach the source, report what is missing without summarising from memory.
3. Write the summary, length: {{task.length}}. Quote exact words where the wording matters, with the page or section.

## Return the result

- With a reading-list instance, create or update the `source` note with author, date, location and grounds for trust. Save the `summary` note and link it with `flowkit link <instance> <summary> summarises <source>@<edition>`. If you took an item from the queue, finish it with `flowkit set <instance> queue.<name> status=read summary=<id>`. Return the registered note id as `summary` and the short `answer`.
- For a single call, return the full summary as `summary_text` and the short `answer`. If the caller asks for a note or its project rules require one, use the caller's instructions for where and how to write it, including its folders, note types, templates and links. Keep `summary` for results saved in a reading-list instance.
