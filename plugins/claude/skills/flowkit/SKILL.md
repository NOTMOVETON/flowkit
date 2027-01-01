---
name: flowkit
description: Use FlowKit in this project. Lists its instances, skills and extensions, or opens the instance or skill the person names. Use when the person mentions FlowKit, one of its instances, or a method of this project.
---

FlowKit keeps the methods, notes and state of a project. Use tools named `flowkit_<command>` when available. In a shell use `flowkit <command>`.

Decide by what follows the name of this skill, or by the request of the person.

1. **Nothing named.** Call `flowkit_open` without an address. Tell the person in a few lines which instances there are, what each is for and which works are active. Offer the skills that fit the request.
2. **An address**, such as `robotics.arm` or `robotics.arm.plan`. Call `flowkit_open` with it in `address`. An address of an instance shows its rules, folders and skills. An address of a skill gives the instructions to follow; `flowkit_brief` shows its inputs first when they are unclear.
3. **A task in plain words.** Open the project, choose the instance and skill whose descriptions fit and open the skill. Ask when two fit equally well.
4. **A method that no instance covers.** `flowkit_extensions` lists the extensions. Open `ext:<extension>.<skill>` for a single call; give the instance you work in as `from` when the call is about it. `flowkit_connect` makes a lasting instance; ask the person first.

While you work:

- Edit notes directly. Edits made with the editing tools are registered automatically; after changing files another way, or in a folder without notes so far, call `flowkit_register`. It takes whole folders too.
- An edit that was stopped, or `changed_outside`, means that somebody changed the note before you. Show the person the difference and ask: `flowkit_accept` keeps it, `flowkit_revert` restores the registered text, or leave it.
- A note moved to another instance keeps its id and links; if it was edited too, give `moved_from` as `<address>:<id>`.
- Long lists come in pages: `counts` or `total` tells that there is more, `limit` and `offset` give it.
- Find notes with `flowkit_search` (without `instance` in the whole project; give two or three rewordings in `also`), `flowkit_map` and `flowkit_read`. Record what a link means with `flowkit_link`; `flowkit_types` lists the relations.
- Keep the work you carry out current with `flowkit_set`.
- When the person wants you to work with an instance, call `flowkit_follow` with it: you then hear what others do there. Opening it binds you to nothing. `flowkit_unfollow` ends it.
- `flowkit_wait` returns at the next such event, or with `paths` when one of these files is saved. Use it where nothing wakes you while idle. When it reports that time ran out, call it again.
- Hand work to a subagent: call `flowkit_assignments_create` with `delegate`, then start the subagent with the `id` of the answer in its task. It calls `flowkit_open` with the id in `assignment`, which makes it the executor.
- Use `flowkit_call` for operations. Never run extension files directly.
- `flowkit_programs` lists programs. Start one with `flowkit run <instance> <program>` in the shell only at the owner's explicit request. If you suggest it, wait for consent. Stop it like any other terminal task.
- When earlier texts are lost, call `flowkit_open` with `full`.

A tool that answers `project_required` needs the absolute path of the project in `project_root`. An answer that asks for a person means a command such as `flowkit allow`, `flowkit install` or `flowkit approve`: give the person the exact command and let them run it in their own terminal.
