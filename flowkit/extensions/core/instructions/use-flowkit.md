# Use FlowKit

Find your task among the headings. `<instance>` is an address such as `robotics.arm`, `<note>` a path in the instance or an id. `flowkit help <command>` lists all arguments.

## Enter and choose

- `flowkit open`, `flowkit open <instance>` and `flowkit open <instance>.<skill>` give the texts for the project, an instance and a skill. Entries you already have are left out; `--full` repeats them. After you lost earlier messages run `flowkit reset` first. `--budget <characters>` limits the size.
- `flowkit brief <address>` shows what a skill or operation takes and returns, without starting it. A skill opened without `--inputs` names the fields that are still missing.

Lists come in pages: `counts` or `total` says that there is more, `--offset` gives it.

## Find something

- `flowkit search <instance> "<words>"` searches one instance, `flowkit search "<words>"` all. `--tree <address>` adds the instances inside its folder, `--project` takes all that are visible. `--type` and `--folder` narrow it; repeat without them when nothing fits.
- `--depth 1` adds notes one link away, in other instances too, `--archive` adds closed works.
- `flowkit map <instance> [<folder>]` lists folders and notes, `flowkit links <instance> <ref>` shows what a note links to and what links to it.
- `flowkit read <instance> <ref>` gives the file of a note, for you to read, and tells whether it changed since it was registered. A `<ref>` is `[<address>:]<id>[@<edition>]`.

## Keep notes

- New file or your own edit: `flowkit register <instance> <path>... [--type <type>] [--about "<line>"]`. A folder takes all new files in it, `.` the whole instance. The answer names links without a meaning, broken links and notes that rely on this one. Give `--about` for one file at a time. `ignored_path` means that the file is no note here; `--force` registers one that only the map or git ignores.
- `flowkit ignore <instance> --add "build/**"` keeps files such as build output out of the map, `--remove` undoes it.
- A file you moved without editing is followed by itself, into another instance too. If you also edited it, register the new path with `--moved-from <old path>`, or `<old address>:<id>` from another instance.
- `flowkit check <instance>` finds `changed`, `new`, `missing` and `moved` files. `other_unregistered` counts files that do not look like notes.
- `changed_outside` or `outside: true`: somebody changed the text before you. Show the owner the difference and ask: `flowkit accept` (`--moved-from` if it moved since), `flowkit revert` (drops your edits too) or leave it. Ask about a missing file too: `revert` restores it, `forget` drops a note nothing refers to.
- `flowkit describe <instance> <note or folder>` changes `--about`, `--type`, `--id` and `--on-change`. A change rule is `notify`, `{hint: <text>}` or `{operation: <name>}`; `null` removes it.
- `flowkit link <instance> <note> <relation> <target>...` and `flowkit unlink` with the same arguments. `flowkit types <instance>` explains types and relations.
- `<target>@<edition>` pins a link: FlowKit keeps that text in the archive while something points to it. Pin the current edition when you rely on it; older ones are gone unless pinned.
- When a note changes, notes that link to it get a notice. `flowkit notices <instance>` lists them; check them, then run it with `--ack`.
- `flowkit problems <instance>` lists lost links and materials, notes without links, unregistered files and folders without a description.

## Works

- Create: `flowkit set <instance> works.<name> title="<title>"`, with `question="..."`, `parent=<work>` or `after=[<work>]` as needed.
- Order: a work in `after` must be closed before this one can start. A cancelled one does not block; check a work whose `cancelled_prerequisites` names one. `flowkit move <instance> works.<name> before <other>` changes the queue among siblings. `urgent=true` puts a work ahead of the queue.
- Start: `flowkit open <instance>.<skill> --work <name>` shows the record and makes an open work active. Without a fitting skill, and to continue a paused work, use `status=active`.
- Keep current, several fields at once: `now="..."`, `open+="<small question>"`, `open-="<the same text>"`, `materials+=<ref>`, `<field>=` to clear. Give a big question a work of its own.
- Finish: `status=done outcome="<what came out>"`, or `status=cancelled` if the owner agreed. Close works below it first. The record moves to the archive with the editions of its materials, and the parent keeps the outcome in one line. `flowkit reopen <instance> works.<name>` brings it back.
- `flowkit state <instance> works.<name>` shows one work, closed ones too.
- `field_changed` means that this field is not what you last saw: somebody else changed it, or you never looked. The error shows its value. Decide which is right.

Values are plain text, kept as you write them. Only `[a, b]`, `{a: b}`, numbers, `true`, `false`, `null` and a value with quotes of its own are read as YAML; the text 42 is `now='"42"'`. Other parts of the state work the same way: `flowkit set <instance> <part>.<record> <field>=<value>`, and for a single document `flowkit set <instance> <part> <field>.<field>=<value>`. `flowkit set <instance> <part>.<record> --remove` deletes a record that is not a work.

## Call another method

- A skill may show routes under `use.<name>`. Open the address given there; the called skill then gets what this skill adds.
- An extension without an instance: `flowkit open ext:<extension>.<skill>`, with `--from <instance>` when it is about that one. It has no folder and no state, so keep its result yourself. `flowkit extensions` lists what is installed.
- Extension code runs only through `flowkit call <instance> <operation> '<inputs>' --request-id <key>`. Use a new key for each request and the same one when an answer was lost. After `state_changed` repeat it: others changed the same field meanwhile.

## Hand work to a subagent

1. `flowkit assignments.create <address> --inputs '<brief>' --delegate --request-id <key>`, with `--work`, `--instructions` or `--from` as needed. Then start the subagent with the `id` of the answer in its task.
2. The subagent runs `flowkit open --assignment <id>` with a `--session` key of its own and so becomes the executor, works, and sends `flowkit assignments.complete <id> --outputs '<result>' --request-id <key>`. If the brief is unusable, it sends `flowkit assignments.problem` and you answer with `flowkit assignments.correct`.
3. Read the result with `flowkit assignments.get <id>` and judge its content; FlowKit checked only its form. `assignments.problem` sends it back.

It sees the brief, not your conversation. Where a contract asks for an object with the single field `file` or `path`, give a path from the project root: `file` is copied now, `path` is read later. The subagent reads it with `flowkit assignments.attachment <id> /<field>`. `flowkit assignments.resume` lists your assignments after an interruption.

## Wait for the owner

`flowkit wait <instance> <note>... --timeout <seconds>` returns when one of these notes is saved, with the difference. It serves when the owner answers in a file. A change of a note with a change rule is registered by itself; otherwise treat it as the owner's edit.

## Settings and local rules

- `flowkit settings <instance>` lists values and defaults, `flowkit settings <instance> <name> <value>` stores one.
- The rest is in `instance.yaml`: `description`, `project` facts, `rules` for all skills, `extensions` that are visible, `places`, `state` parts to switch off, own `types`, and for each skill under `skills` either `false` or `add`, `replace` and `use`. `flowkit rules <instance>` shows what is in effect and where it comes from. Agree on a change with the owner, edit the file, then run `flowkit rules <instance> --check`: it names what is wrong.
- After `flowkit connect <extension> <folder>` open the address it gives in `initialize`, with `--from` when it gives `initialize_from`. Notes of the instance around it move along. `flowkit disconnect <instance>` keeps the folder; `--merge-into-parent` gives the notes back.

## Something is broken

- `flowkit status` names broken instances with the reason; the others keep working. `flowkit rules <instance> --check` lists what is wrong in `instance.yaml`. Do what the reason says.
- An instance was renamed or moved: `flowkit relink <old> <new>` corrects all references, routes in `instance.yaml` included. `flowkit problems` names the command.
- `human_required`, `project_not_approved`, `code_not_approved`: the message names the command for the owner. Continue with what does not need it.
- `assignment_changed`: the skill or its rules changed. Create a new assignment.
- `merge_conflict` after a git merge: set the named fields to the right values. `flowkit setup-git` lets git merge maps and state by fields.
- Search misses a note, or names chunks that wait: `flowkit index sync`, then `flowkit index rebuild`.
