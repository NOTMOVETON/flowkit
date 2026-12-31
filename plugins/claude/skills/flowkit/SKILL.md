---
name: flowkit
description: Use FlowKit in this project. Lists its instances, skills and extensions, or opens the instance or skill the person names. Use when the person mentions FlowKit, one of its instances, or a method of this project.
---

FlowKit keeps the methods, notes and state of a project. Its commands are tools named `flowkit_<command>`; without the tools the same commands exist in the shell as `flowkit <command>`.

Decide by what follows the name of this skill, or by the request of the person.

1. **Nothing named.** Call `flowkit_open` without an address. Tell the person in a few lines which instances there are, what each is for and which works are active. Offer the skills that fit the request.
2. **An address**, such as `robotics.arm` or `robotics.arm.plan`. Call `flowkit_open` with it in `address`. An address of an instance shows its rules, folders and skills. An address of a skill gives the instructions to follow; `flowkit_brief` shows its inputs first when they are unclear.
3. **A task in plain words.** Open the project, choose the instance and skill whose descriptions fit and open the skill. Ask when two fit equally well.
4. **A method that no instance covers.** `flowkit_extensions` lists the installed extensions. Open `ext:<extension>.<skill>` with the instance you work in as `from` for a single call. `flowkit_connect` makes a lasting instance; ask the person first.

While you work:

- Edit notes directly. Edits made with the editing tools are registered automatically; after changing files another way call `flowkit_register`.
- Find notes with `flowkit_search`, `flowkit_map` and `flowkit_read`. Record what a link means with `flowkit_link`; `flowkit_types` lists the relations.
- Keep the work you carry out current with `flowkit_set`.
- Wait for the person to save a file with `flowkit_wait`. When it reports that time ran out, call it again.
- Hand work to a subagent with `flowkit_assignments_create`. A subagent opens it with `flowkit_open` and the id in `assignment`.
- Run code of an extension only with `flowkit_call`.
- When earlier texts are lost, call `flowkit_open` with `full`.

A tool that answers `project_required` needs the absolute path of the project in `project_root`. An answer that asks for a person means a command such as `flowkit allow`, `flowkit install` or `flowkit approve`: give the person the exact command and let them run it in their own terminal.
