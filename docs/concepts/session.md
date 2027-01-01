# What is a session, and what is remembered for it?

A session is one conversation of an agent with a project. FlowKit knows it by its session key and remembers, for each key, what that conversation has been told and what it has taken on. So an agent is not given the same texts twice, is not allowed to overwrite a value it has never seen, and hears of exactly the changes that concern it. Several agents, in different environments too, can work in one project at once; each conversation has its own key and its own memory.

## What is remembered for a session

| Remembered | What it does |
|---|---|
| the texts delivered to it | they are not repeated when they would only come along with something else |
| the values of the state it has seen | replacing a value that is not the one it last saw, or that it never saw, is refused with `field_changed` |
| the works it is busy with | others see them marked "also open in another session"; nothing is locked |
| what it is [bound to](binding.md), and the events it has been told | it is told of changes once, and never of its own |
| which edited notes it found on first looking at an instance | it has to ask the owner before registering them |
| the [assignments](assignment.md) it owns or executes | only these two sessions may act on one |

All of this lies in `.flowkit/` on the machine. It is not in git, and it says nothing about the project itself: notes, works and archives are the same for every session.

## Delivered once, and given again on request

An answer of `open` that precedes what was asked for is left out when the session has it. What you ask for by name is given again every time.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit open --session утро > /dev/null
flowkit open robotics --session утро | head -1
flowkit open robotics --session вечер | head -1
```

<!-- output -->
```
...
# robotics
# Working with FlowKit
```

The session `утро` had the entry of the project, so opening `robotics` began with the instance. The session `вечер` had nothing and got the project entry first.

A conversation can lose its earlier messages, for example when its history is compacted or cleared. FlowKit cannot notice that by itself. `flowkit reset` makes it forget what the session received, and `--full` repeats the texts for one call. The plugins reset by themselves when the environment says that history was lost. A reset keeps what the session is bound to.

## Which key a session has

The plugins supply the key. On the command line pass `--session <key>`, the same during the whole conversation. Without it FlowKit takes `FLOWKIT_SESSION`, else the key that the agent environment leaves in the shell, else one made from the terminal. Commands that run with no terminal at all share one key per user and project, and `open` then says so: two agents started that way would hide texts from each other. The exact order and the keys are in [session keys](../contracts/session-keys.md).

A subagent has to be a session of its own, with its own key. Then it receives the texts it needs although its parent has them, and what it writes binds only itself. When it uses the tools of a plugin, it gets such a key by itself. On the command line it has to pass one with `--session`: the shell of a Claude Code subagent carries the key of its parent, and FlowKit cannot tell the two apart.

## Where the line is

Two commands typed one after the other in the same terminal, without `--session`, belong to one session. The same two commands typed in two terminals belong to two. The same conversation is two sessions if it passes two keys: FlowKit sees keys, not conversations.

Most of this memory ends by itself. The bindings go when the session was not used for 30 days. So do the edits it has found. A value it has seen goes 30 days after it saw it. The mark "also open in another session" counts for 12 hours. Assignments stay, and so does the list of delivered texts, until `reset`. So an old conversation that is taken up again without its messages needs a `reset`.

How delivery is confirmed, so that an answer that got lost is given again, is in [delivery](../contracts/delivery.md); what happens when several sessions write at once is in [work in parallel](../scenarios/work-in-parallel.md).
