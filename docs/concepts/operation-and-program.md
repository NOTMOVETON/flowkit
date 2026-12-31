# Is it an operation or a program?

An operation answers one call and ends. A program keeps running. Both are code that an extension carries, and that code is reached only through commands: an agent edits notes and source code directly, as files, but never runs the files of an extension itself and never edits a map or the state by hand. An agent runs an operation through `flowkit call`; a program only a person starts, with `flowkit run` in a terminal. If what you need is "compute this now and give me the answer", it is an operation. If it is "stay there and serve, or watch, until I stop you", it is a program.

## Where the line is

The example extension `reading-list` has one of each, over the same queue of things to read.

- "Give me the next thing to read" is an operation, `next`. It reads the queue, marks an item as being read, returns it and ends.
- "Show the queue on a page in the browser" is a program, `board`. It listens on a port until somebody stops it.

| | Operation | Program |
|---|---|---|
| Started by | an agent or a person, with `call`; a [change rule](change-rule.md) | a person, with `run`; the service manager once a person allowed that |
| Lives | until it answers, at most 1 to 300 seconds as declared (10 by default) | until it is stopped |
| Is given | inputs and the state as JSON on standard input; an environment that holds nothing but its secrets | the person's environment, variables that name the project and the instance, and its secrets |
| Answers | one JSON object: a result, what of the state it changes, and which files it wrote | whatever it likes; in the project it works with `flowkit` commands, like an agent |
| Declared under | `operations` | `programs` |

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list reading
flowkit set reading queue.dds title="Обзор DDS" status=waiting
flowkit call reading next --request-id первый
flowkit programs
```

<!-- output -->
```
...
found: true
name: dds
item:
  title: Обзор DDS
  status: reading
saved:
- queue
programs:
- instance: reading
  program: board
  description: A page in the browser with the works and the queue
  url: http://127.0.0.1:8321/
  running: []
  service: false
  start: flowkit run reading board
```

The operation has answered and is gone; `running` of the program is empty until a person starts it.

Both need the approval of the extension's code by a person. An agent that tries to start a program is refused and given the command to pass on:

```
$ flowkit run reading board          # without a terminal
error:
  code: human_required
  message: 'Only a person can run run, in an interactive terminal: flowkit run reading board'
  details:
    command: run
```

`flowkit programs` shows an agent which programs there are, whether they run and the command for the person.

## Is code needed at all

Most of a method needs neither. An agent edits notes, links them and keeps the state with commands that exist already, and what it has to know is an instruction of a skill. Write an operation when the answer must be computed the same way every time, when the work needs a [secret](secret.md) that the agent must not see, or when a rule of the state has to hold, such as choosing the next item by priority. Write a program when something has to be there between the commands of the agents.

Extensions have no schedules. To run something every night, write your own script outside FlowKit that uses the `flowkit` command, and give it to the scheduler of your system.

What an operation receives and may return is in [operation calls](../contracts/operation-call.md), what `run` guarantees in [programs](../contracts/programs.md); how to write them is in [write an operation](../scenarios/write-operation.md) and [write a program](../scenarios/write-program.md).
