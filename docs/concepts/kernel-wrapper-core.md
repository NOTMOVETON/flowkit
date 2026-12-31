# What are the kernel, a wrapper and Core?

The kernel is the mechanisms of FlowKit: commands, storage, search and checks. A wrapper is a thin layer between the kernel and an agent environment, such as the command line or a plugin of Claude Code. Core is the extension that comes with FlowKit: the standard texts and definitions that every project has. The kernel enforces, a wrapper connects, Core advises and defines.

```
 agent environment      Claude Code, Codex, a shell
        │
 wrapper                plugin: tools and hooks   │   command line
        │
 kernel                 one table of commands
        │        ┌──────────────┼───────────────┐
        │     context        storage          state, search, operations
        │
 extensions             Core, installed ones, working folders      (per user)
        │
 project                flowkit.yaml                               (in git)
   ├─ instance          instance.yaml, map.yaml, notes, state/, archive/
   └─ instance
       └─ instance
```

## The kernel

The kernel holds one table of commands. The command line, the tools of a plugin and the [command reference](../reference/commands/project.md) are all made from it, so a command takes the same arguments and does the same everywhere. Every file format, every check and every approval is in the kernel. It knows no method: nothing in it says what a note about robotics is or how to review a decision. Where each part of it lies is in the [code map](../architecture/code-map.md).

Its parts are built to be replaced: methods of search, embedders, kinds of state, sources of extensions, service managers and wrappers are registered behind small interfaces. Which parts those are is in [extension points](../architecture/extension-points.md).

## A wrapper

A wrapper translates between one environment and the kernel. It decides nothing about your data. The wrappers are the command line, the MCP server that gives the commands to an agent as tools, and the hooks of Claude Code and Codex.

| Wrapper | What it adds |
|---|---|
| command line (`flowkit`) | Every command, including those only a person may run. All an agent without a plugin needs |
| plugin of Claude Code or Codex | The commands as tools, the entry of the project when a session starts, registration of notes the agent edits with its editing tools, and what else the environment allows |

The command line does everything a plugin does; a plugin makes the same things happen without being asked. An agent with a shell runs `flowkit open` itself and `flowkit register` after an edit; a plugin does both by itself. Either way the same kernel command runs and the same result is written. What works by itself in which environment, and what has been observed in a running program, is in [environments](../contracts/environments.md). What a wrapper does and what the kernel never leaves to it is in [wrappers](../architecture/wrappers.md).

## Core

Core is an extension: it has an `extension.yaml` of the same format, and any project can apply it to a folder with `flowkit connect core <folder>`. It contains

- the text "Working with FlowKit" and the default of [who decides what](who-decides.md), which open every project;
- the general form of a [brief](brief.md) and of a result, which a skill gets when it declares none of its own;
- the rule how to write a note, which other extensions include in their skills;
- the skills `frame`, `initialize` and `use-flowkit`;
- the note type `note` and the relations `based_on`, `part_of`, `requires`, `refines`, `illustrates` and `about`;
- the state part `works`, which other extensions include as `core.works`. The rules of works themselves are enforced by the kernel.

Core differs from other extensions in how it gets there. Nothing has to be installed or declared: it comes with the program and changes when the program is upgraded, and every instance sees it, whatever the instance allows of other extensions. It cannot be replaced:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit extensions
```

<!-- output -->
```
...
core: core@1.0.0
...
```

<!-- run: fails -->
```sh
mkdir ~/my-core && printf 'format: 2\nid: core\nversion: 9.0.0\ndescription: Mine\nskills:\n  one: {description: One, instructions: one.md}\n' > ~/my-core/extension.yaml
echo "Do one thing." > ~/my-core/one.md
flowkit install ~/my-core
```

<!-- output -->
```
error:
  code: reserved_id
  message: The id core belongs to the bundled Core.
...
```

Writing `core` under `extensions` in `flowkit.yaml` is refused too, as `invalid_project`. An extension may state which Core it needs (`requires: {core: ">=1.0"}`); when the program brings another one, the extension is refused with `core_incompatible`.

## Where the line is

Two rules look alike and live in different places.

"A work cannot be started before the works it comes after are closed" is a mechanism. It is in the kernel: `set` refuses with `blocked`, and no text of an extension or of an instance changes that.

"Ask the owner before you cancel a work" is behaviour. It is a text of Core that agents read and follow; the kernel accepts the cancellation. An instance may move this line with a [local rule](../contracts/local-rules.md).

So: when something must hold whatever an agent does, look for it in the kernel and in [the contracts](../contracts/works.md). When it is advice on how to work, it is in Core or another extension, and an instance can change it. When the question is how it reaches the agent in this environment, it is the wrapper.
