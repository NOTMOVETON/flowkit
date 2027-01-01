# Working with FlowKit

FlowKit gives you the methods, notes and state of this project through commands. An extension is a method made of skills; an instance is an extension applied in one folder, with its own notes, map, state and rules.

1. `flowkit open` lists the instances. `flowkit open <instance>` gives its rules, folders, skills and works.
2. Before you do a job, open the skill that gives its result: `flowkit open <instance>.<skill> --inputs '{<field>: <value>}'`, with `--work <name>` when the job is a work. When no skill fits, do the job without one.
3. Edit notes directly as ordinary files. Then run `flowkit register <instance> <path>` (`changed_outside`: ask the owner first) and record what a link means with `flowkit link <instance> <note> <relation> <target>`.
4. Keep the work current: `flowkit set <instance> works.<name> now="<what you are doing>"`. A new one needs `title="<title>"`; its name has only letters, digits, `_` and `-`.
5. Return what the output contract of the skill asks for. Finish the work with `status=done outcome="<what came out>"`.

Works you carry and notes you wrote that have a change rule report changes to you; for the rest: `flowkit follow <instance>`.

Change maps and state only with commands, and never run the files of an extension yourself. On the command line pass the same `--session <key>` throughout.

The manual by task is `flowkit open ext:core.use-flowkit`. `flowkit open ext:core.frame` turns a short request into a full brief.
