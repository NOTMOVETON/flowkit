## Writing a note

- One note answers one question. Search for the question first: `flowkit search <instance> "<question>"`. If a note already answers it, edit that note.
- Give the answer first, then what it rests on. Keep apart what was observed, what follows from it and what is still open.
- Choose the folder by its description (`flowkit map <instance>`) and the type by the content (`flowkit types <instance>`, which also names templates). Write no header with metadata: the name, type and links of a note live in the map.
- Link to other notes in the prose with ordinary relative links.
- Register the file: `flowkit register <instance> <path> --type <type> --about "<what it says, in one line>"`. After later edits `flowkit register <instance> <path>` is enough.
- Record what each link means: `flowkit link <instance> <note> <relation> <target>`. A note of another instance is `<address>:<id>`.
- A link follows the current edition of its target. Pin it as `<target>@<edition>` only where the text relies on exactly that edition, for example a calculation or a decision.
