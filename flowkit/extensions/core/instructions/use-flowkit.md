# Use FlowKit

`<instance>` is an address such as `robotics.arm`, `<note>` a path in the instance or an id. `flowkit help <command>` lists arguments.

## Enter and choose

- `flowkit open [<instance>[.<skill>]]` gives the texts for the project, an instance or a skill. What you ask for comes in full; texts around it that you have stay out, `--full` repeats them. After losing earlier messages run `flowkit reset` first. `--budget <characters>` limits the size.
- `flowkit brief <address>` shows what a skill or operation takes and returns.

Lists come in pages: `counts` or `total` says there is more, `--offset` gives it.

## Find something

- `flowkit search [<instance>] "<question>" --also "<other words>" "..."`: the question as asked and 2–3 rewordings, the first in the exact terms of an expert, in Russian and English where terms differ. Without an instance it searches all; `--tree <address>` adds the instances inside its folder, `--project` takes all that are visible, `--archive` adds closed works. `--type`, `--folder` narrow it.
- A good hit without the answer: read the notes in its `links`. Nothing fits: drop the filters, then add `--careful`, which takes seconds.
- `flowkit map <instance> [<folder>]` lists folders and notes, `flowkit links <instance> <ref>` all links of a note.
- `flowkit read <instance> <ref>` gives the file of a note and tells whether it changed since it was registered. A `<ref>` is `[<address>:]<id>[@<edition>]`.

## Keep notes

- New file or your own edit: `flowkit register <instance> <path>... [--type <type>] [--about "<line>"]`. A folder takes all new files in it, `.` the whole instance. `--force` registers one that the map or git ignores (`ignored_path`).
- `flowkit ignore <instance> --add "build/**"` keeps files out of the map, `--remove` undoes it.
- A file you moved without editing is followed by itself, into another instance too. If you also edited it, register the new path with `--moved-from <old path>`, or `<old address>:<id>` from another instance.
- `flowkit check <instance>` finds `changed`, `new`, `missing` and `moved` files.
- `changed_outside` or `outside: true`: somebody changed the text before you. Show the owner the difference, ask: `flowkit accept` (`--moved-from` if it moved since), `flowkit revert` (drops your edits too) or leave it. Ask about a missing file too: `revert` restores it, `forget` drops the note.
- `flowkit describe <instance> <note or folder>` changes `--about`, `--type`, `--id`, `--on-change`. A change rule is `notify`, `{hint: <text>}` or `{operation: <name>}`, the last two also with `urgent: true`; `null` removes it.
- `flowkit link <instance> <note> <relation> <target>...` and `flowkit unlink` with the same arguments. `flowkit types <instance>` explains types and relations.
- `<target>@<edition>` pins a link: FlowKit keeps that text while something points to it. Pin the current edition when you rely on it.
- When a note changes, those that link to it get a notice. `flowkit notices <instance>` lists them, `--ack` when checked.
- `flowkit problems <instance>` lists lost links, unregistered files, unmet needs for secrets and what lacks a link or description.

## Works

- Create: `flowkit set <instance> works.<name> title="<title>"`, with `question="..."`, `parent=<work>` or `after=[<work>]` as needed.
- Order: a work in `after` must be closed before this one can start. A cancelled one does not block; `cancelled_prerequisites` names it. `flowkit move <instance> works.<name> before <other>` changes the queue among siblings. `urgent=true` does not move a work: it comes first among the active ones of the project, and news of it is urgent.
- Start: `flowkit open <instance>.<skill> --work <name>` shows the record and makes an open work active. Without a fitting skill, and to continue a paused work, use `status=active`.
- Keep current, several fields at once: `now="..."`, `open+="<small question>"`, `open-="<the same text>"`, `materials+=<ref>`, `<field>=` to clear. Give a big question a work of its own.
- Finish: `status=done outcome="<what came out>"`, or `status=cancelled` if the owner agreed. Close works below it first. The record moves to the archive, the parent keeps the outcome in one line. `flowkit reopen <instance> works.<name>` brings it back.
- `flowkit state <instance> works.<name>` shows one work, closed ones too.
- `field_changed`: the field is not what you last saw, or you never looked. The error shows its value.

Values are plain text. Only `[a, b]`, `{a: b}`, numbers, `true`, `false`, `null` and a value with quotes of its own are read as YAML; the text 42 is `now='"42"'`. Other state parts work alike: `flowkit set <instance> <part>.<record> <field>=<value>`, and for a single document `flowkit set <instance> <part> <field>.<field>=<value>`. `flowkit set <instance> <part>.<record> --remove` deletes a record that is not a work.

## Call another method

- A skill may show routes under `use.<name>`. Open the address given there; the called skill then gets what this skill adds.
- An extension without an instance: `flowkit open ext:<extension>.<skill>`, with `--from <instance>` when it is about that one. Keep its result yourself. `flowkit extensions` lists what is installed.
- Extension code runs only through `flowkit call <instance> <operation> '<inputs>' --request-id <key>`. Use a new key for each request and the same one when an answer was lost. After `state_changed` repeat it: others changed the same field.

## Use a secret

- `flowkit secrets [<instance>]` shows what methods need, under which names, and the command for the owner when something is missing. `secrets: {<need>: <name>}` in `instance.yaml` chooses another name.
- An operation gets its secrets by itself. For another program take the path from `flowkit secrets --path <name>`, as in `ssh -i <path>`, and do not open the file.
- For a new secret ask the owner to run `flowkit set-secret <name>`, never to paste it into the conversation.

## Hand work to a subagent

1. `flowkit assignments.create <address> --inputs '<brief>' --delegate --request-id <key>`, with `--work`, `--instructions` or `--from` as needed. Then start the subagent with that `id` in its task.
2. The subagent runs `flowkit open --assignment <id>` with a `--session` key of its own and so becomes the executor, works, and sends `flowkit assignments.complete <id> --outputs '<result>' --request-id <key>`. If the brief is unusable, it sends `flowkit assignments.problem` and you answer with `flowkit assignments.correct`.
3. Read the result with `flowkit assignments.get <id>` and judge its content; FlowKit checked only its form. `assignments.problem` sends it back.

It sees the brief, not your conversation. Where a contract asks for an object with the single field `file` or `path`, give a path from the project root: `file` is copied now, `path` is read later. The subagent reads it with `flowkit assignments.attachment <id> /<field>`. `flowkit assignments.resume` lists your open assignments.

## Hear of changes

- When the owner wants you to work with an instance, or a skill says so, run `flowkit follow <instance>`: you hear of changes and new files under a change rule, and of works. `flowkit unfollow <instance>` ends it, `flowkit follow` lists what binds you.
- You also hear of a work you made active, its materials, and answers in notes with a change rule that you wrote.
- If nothing wakes you when idle, `flowkit wait <instance>` returns at the next such event, `flowkit wait <instance> <note>...` when one of the notes is saved.
- `flowkit programs` lists programs that only the owner starts.

## Settings and local rules

- `flowkit settings <instance>` lists values and defaults, `flowkit settings <instance> <name> <value>` stores one.
- The rest is in `instance.yaml`: `description`, `project` facts, `rules` for all skills, `extensions` that are visible, `places`, `state` parts to switch off, own `types`, and for each skill under `skills` either `false` or `add`, `replace` and `use`. `flowkit rules <instance>` shows what is in effect and where it comes from. Agree on a change with the owner, edit the file, then run `flowkit rules <instance> --check`.
- After `flowkit connect <extension> <folder>` open the address it gives in `initialize`, with `--from` when it gives `initialize_from`. Notes of the instance around it move along. `flowkit disconnect <instance>` keeps the folder; `--merge-into-parent` gives the notes back.

## Something is broken

- `flowkit status` names broken instances with the reason.
- An instance was renamed or moved: `flowkit relink <old> <new>` corrects references.
- `human_required`, `project_not_approved`, `code_not_approved`: the message names the command for the owner. Go on with what does not need it.
- `assignment_changed`: the skill or its rules changed. Create a new assignment.
- `merge_conflict` after a git merge: set the named fields right.
- Search says `waiting`: `flowkit index sync`. Search finds registered text only.
