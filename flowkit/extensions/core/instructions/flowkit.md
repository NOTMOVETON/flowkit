# Working with FlowKit

An extension supplies skills. An instance applies an extension in one folder with its own notes, map, state and rules.

1. `flowkit open` lists instances. `flowkit open <instance>` gives its rules, folders, skills and works.
2. Open the skill that fits the job: `flowkit open <instance>.<skill> --inputs '{<field>: <value>}'`, with `--work <name>` for a work. Go ahead when no skill fits.
3. Edit notes as files, then `flowkit register <instance> <path>` (`changed_outside`: ask first). Record links with `flowkit link <instance> <note> <relation> <target>`.
4. Keep work current: `flowkit set <instance> works.<name> now="<current step>"`. A new work needs `title="<title>"`; its name uses only letters, digits, `_` and `-`.
5. Follow the skill's output contract. Finish work with `status=done outcome="<result>"`.

You hear about your active works and notes you wrote with change rules. For other changes use `flowkit follow <instance>`.

Change maps and state only through commands. Keep one `--session <key>` in the shell. Never run extension files directly. Use `flowkit run` only at the owner's explicit request. If you suggest it, wait for consent.

Only record or fix a remark at the owner’s explicit request. Record with `flowkit feedback.add` and find remarks with `flowkit feedback.list`.

`flowkit open ext:core.use-flowkit` gives the manual. `flowkit open ext:core.frame` turns a short request into a brief.
