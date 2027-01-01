# Use FlowKit

`<instance>` is an address like `robotics.arm`, `<note>` a path or id. See `flowkit help <command>`.

## Enter and choose

- `flowkit open [<instance>[.<skill>]]` opens the project, an instance or a skill. The requested text is complete. `--full` repeats surrounding texts, `--budget <characters>` limits size. Run `flowkit reset` after losing earlier messages.
- `flowkit brief <address>` shows the input and output contracts.

Page through lists with `--offset`. See `counts` or `total`.

## Find something

- `flowkit search [<instance>] "<question>" --also "<other words>" "..."`: give 2–3 rewordings, expert terms first, in Russian and English where they differ. Omit the instance to search all. `--tree <address>` includes its descendants, `--project` all visible instances, `--archive` closed works. `--type` and `--folder` narrow it.
- Follow a good hit’s `links`. If nothing fits, drop filters, then try `--careful` (takes seconds).
- `flowkit map <instance> [<folder>]` lists folders and notes, `flowkit links <instance> <ref>` all links of a note.
- `flowkit read <instance> <ref>` gives the file and flags changes since registration. A `<ref>` is `[<address>:]<id>[@<edition>]`.

## Keep notes

- `flowkit register <instance> <path>... [--type <type>] [--about "<line>"]`. A folder takes its new files, `.` the whole instance. Use `--force` for `ignored_path`.
- `flowkit ignore <instance> --add "build/**"` excludes from the map, `--remove` undoes it.
- FlowKit follows unchanged moves between folders and instances. If you also edit, register with `--moved-from <old path>` or `<old address>:<id>`.
- `flowkit check <instance>` finds `changed`, `new`, `missing` and `moved` files.
- `changed_outside` or `outside: true`: show the owner the outside change and agree on `flowkit accept` (`--moved-from` if it moved since), `flowkit revert` (drops your edits too) or leave it. For missing files ask about `revert` (restore) or `forget` (drop the note).
- `flowkit describe <instance> <note or folder>` changes `--about`, `--type`, `--id`, `--on-change`. A change rule is `notify`, `{hint: <text>}` or `{operation: <name>}`, the last two also with `urgent: true`; `null` removes it.
- `flowkit link <instance> <note> <relation> <target>...` and `flowkit unlink` with the same arguments. `flowkit types <instance>` explains types and relations.
- `<target>@<edition>` pins a link. FlowKit keeps that edition while something points to it. Pin the edition you rely on.
- Linked notes get change notices. `flowkit notices <instance>` lists them, `--ack` when checked.
- `flowkit problems <instance>` lists lost links, unregistered files, unmet needs for secrets and what lacks a link or description.

## Works

- Create: `flowkit set <instance> works.<name> title="<title>"`, with `question="..."`, `parent=<work>` or `after=[<work>]` as needed.
- Order: close prerequisites in `after` before starting. Cancelled ones are listed in `cancelled_prerequisites` and allow a start. `flowkit move <instance> works.<name> before <other>` changes the queue among siblings. `urgent=true` puts it first among active works, keeps its queue position and makes its news urgent.
- Start: `flowkit open <instance>.<skill> --work <name>` shows the record and activates an open work. Use `status=active` for paused works or when no skill fits.
- Update several fields: `now="..."`, `open+="<small question>"`, `open-="<the same text>"`, `materials+=<ref>`, `<field>=` to clear. Give a big question a work of its own.
- Finish: `status=done outcome="<what came out>"`, or `status=cancelled` if the owner agreed. Close children first. The archive keeps the record, the parent keeps the outcome. `flowkit reopen <instance> works.<name>` brings it back.
- `flowkit state <instance> works.<name>` shows a work, closed or open.
- `field_changed`: the field changed since you saw it, or is new to you. The error shows its value.

Values are text except YAML lists, maps, numbers, `true`, `false`, `null` and quoted values. Write `now='"42"'` for the text 42. For other state use `flowkit set <instance> <part>.<record> <field>=<value>`, and for a single document `flowkit set <instance> <part> <field>.<field>=<value>`. `flowkit set <instance> <part>.<record> --remove` deletes a record that is not a work.

## Call another method

- Open a route at the address under `use.<name>`. The called skill gets the route’s added instructions.
- One-off use: `flowkit open ext:<extension>.<skill>`. Pass `--from <instance>` for the caller’s context, folder structure and note rules. Routes and assignments to `ext:` also carry them when there is a caller. Keep the one-off result yourself. `flowkit extensions` lists installed extensions.
- Run extension code through `flowkit call <instance> <operation> '<inputs>' --request-id <key>`. Use a fresh key per request. Reuse it after a lost answer. Retry after `state_changed`.

## Use a secret

- `flowkit secrets [<instance>]` lists needs, names and the command for the owner. Rename via `secrets: {<need>: <name>}` in `instance.yaml`.
- Operations get secrets directly. For other programs use `flowkit secrets --path <name>`, as in `ssh -i <path>`, and do not open the file.
- Ask the owner to run `flowkit set-secret <name>`. Never ask for the value.

## Hand work to a subagent

1. `flowkit assignments.create <address> --inputs '<brief>' --delegate --request-id <key>`, with `--work`, `--instructions` or `--from` as needed. Give the subagent the `id`.
2. The subagent runs `flowkit open --assignment <id>` with its own `--session`, does the work, then sends `flowkit assignments.complete <id> --outputs '<result>' --request-id <key>`. If the brief is unusable, it sends `flowkit assignments.problem` and you answer with `flowkit assignments.correct`.
3. Judge the result from `flowkit assignments.get <id>`. Send it back with `assignments.problem`.

Pass all needed details in the brief. If the contract takes a `file` or `path` object, use a project-relative path. `file` copies now, `path` reads later. Read it with `flowkit assignments.attachment <id> /<field>`. `flowkit assignments.resume` lists your open assignments.

## Hear of changes

- When the owner or skill asks, run `flowkit follow <instance>` for works and files with change rules. `flowkit unfollow <instance>` ends it, `flowkit follow` lists your bindings.
- You also hear of active work you started, its materials and changes to notes you wrote with change rules.
- When idle, `flowkit wait <instance>` waits for an event, `flowkit wait <instance> <note>...` for a named note to be saved.
- `flowkit programs` lists programs that only the owner starts.

## Settings and rules

- `flowkit settings <instance>` lists defaults and values. Set one with `flowkit settings <instance> <name> <value>`.
- Edit `instance.yaml` with the owner’s approval: `description`, `project`, `rules` for all skills, visible `extensions`, `places`, disabled `state` parts, own `types` and `skills` (`false` or `add`, `replace`, `use`). `flowkit rules <instance>` shows effective rules and sources. After edits run `flowkit rules <instance> --check`.
- `flowkit connect <extension> <folder>` moves notes from the enclosing instance. Open `initialize` from its reply and pass `initialize_from` via `--from` when present. `flowkit disconnect <instance>` keeps the folder, `--merge-into-parent` returns its notes.
- With the owner’s approval, `flowkit extension-rules <extension> --add "<rule>"` adds a rule for every local instance of that extension. Scope it with `--skill <name>`. Rules survive upgrades. Order: extension text, user rules, instance rules.

## Record or fix a remark

- Record only at the owner’s explicit request: `flowkit feedback.add [<target>] --words "<exact quote>" --expected "<expected>" --actual "<actual>"`. Target `flowkit` or an extension id (defaults to the instance’s extension). Give `--instance` and `--skill` when known. When useful, add `--cause "<guess>"` and name relevant examples with `--files <paths>...`. Give the owner the id and target.
- `flowkit feedback.list [<target>]` finds open remarks and `flowkit feedback.show <id>` reads one. Remarks stay on this machine and can include copies of named files. Fix only on request: `flowkit open ext:authoring.fix --inputs '{target: <target>}'` (`authoring` must be installed).

## Something is broken

- `flowkit status` names broken instances with the reason.
- An instance was renamed or moved: `flowkit relink <old> <new>` corrects references.
- `human_required`, `project_not_approved`, `code_not_approved`: give the owner the command from the error and continue other work.
- `assignment_changed`: create a new assignment for the changed skill.
- `merge_conflict` after a git merge: set the named fields right.
- Search says `waiting`: `flowkit index sync`. Search finds registered text only.
