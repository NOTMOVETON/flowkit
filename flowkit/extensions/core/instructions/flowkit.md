# Working with FlowKit

FlowKit gives you the methods, notes and state of this project through commands. An extension is a method made of skills; an instance is an extension applied in one folder, with its own notes, map, state and rules.

1. `flowkit open` lists instances. `flowkit open <instance>` gives its rules, folders, skills and works.
2. Open the skill for the job first: `flowkit open <instance>.<skill> --inputs '{<field>: <value>}'`, with `--work <name>` for a work. If none fits, proceed without one.
3. Edit notes as files. Run `flowkit register <instance> <path>` (`changed_outside`: ask the owner first). Record links with `flowkit link <instance> <note> <relation> <target>`.
4. Keep work current: `flowkit set <instance> works.<name> now="<what you are doing>"`. New works need `title="<title>"`. Use only letters, digits, `_` and `-` in names.
5. Follow the skill's output contract. Finish with `status=done outcome="<what came out>"`.

You hear of changes to works you carry and notes you wrote that have change rules. For others use `flowkit follow <instance>`.

Change maps and state only through commands. Keep one `--session <key>` in the shell. Never run extension files directly. Use `flowkit run` only at the owner's explicit request. If you suggest it, wait for consent.

Manual: `flowkit open ext:core.use-flowkit`. For a full brief from a short request: `flowkit open ext:core.frame`.
