# How does FlowKit avoid telling a session the same twice?

FlowKit remembers for each session which sections of the [entries](entries.md) it has received, as the name of the section and a digest of its text. An answer of `open` leaves out a section the session has in exactly this text, unless the session asked for that very entry. A section counts as received only after somebody has confirmed that the answer arrived. If the confirmation is missing, the worst that happens is that a text comes twice; no text is held back that was not written out for this session before.

This holds for the texts of entries. The parts of a [skill](skill-text.md) are given every time, because an agent needs them complete in front of it, and `brief` neither looks at this memory nor writes to it.

## The usual path

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
printf 'rules: Числа всегда с единицами измерения.\n' >> robotics/reading/instance.yaml
-->

A session enters an instance for the first time. It gets the project part and the entry:

<!-- run -->
```sh
flowkit open robotics.reading --session talk | grep '^# '
```

<!-- output -->
```
# Working with FlowKit
# Project
# robotics.reading
# Reading list
```

Then it opens a skill there. Both entries belong in front of a skill, but the session has them:

<!-- run -->
```sh
flowkit open robotics.reading.read --session talk | grep '^# '
```

<!-- output -->
```
# robotics.reading.read
...
# Read a source
...
```

Now the owner changes the rules of the instance. Only this section comes again, in its new text:

<!-- run -->
```sh
sed -i 's/^rules: .*/rules: Числа всегда с единицами и погрешностью./' robotics/reading/instance.yaml
flowkit open robotics.reading.read --session talk | head -6
```

<!-- output -->
```
## Rules of `robotics.reading`

Числа всегда с единицами и погрешностью.

# robotics.reading.read

```

The close counter-case is a session that asks for the entry itself. It gets every section of it, although nothing has changed since; only the project part in front stays away:

<!-- run -->
```sh
flowkit open robotics.reading --session talk | grep '^#* '
```

<!-- output -->
```
# robotics.reading
# Reading list
## Rules of `robotics.reading`
## Folders
## Skills
```

## What is remembered

A section is remembered under the name that stands in `delivered`: `<address>:<area>:<part>`, for the project part without an address. So the same text in two instances counts as two sections, and an instance that gets another address begins anew. What is stored is the SHA-256 of the text, not the text.

- **A changed text comes again as a whole section.** This includes texts that change by themselves: a new active work or another number of edited files makes `state:works` or `storage:files` a new text, and it stands in front of the next skill that is opened.
- **A text that disappears is not taken back.** If the rules of an instance are deleted, the session is not told; the section is only absent from later entries.
- **Sections are independent.** An entry of an extension is split at its parts, so state that has changed does not repeat the instructions around it.
- **Each session has its own memory.** A subagent has [its own key](session-keys.md) and gets everything that its caller has already read. Nothing passes from one key to another.
- **Each project has its own memory.** It lies in `.flowkit/store.sqlite3` on this machine. It has no expiry: a section stays received until `reset`, or until the folder `.flowkit` is deleted.

An executor that opens an assignment gets some texts of the entries in another place, among its instructions. They are remembered as the sections of the entry all the same, so neither place repeats the other. [Which texts an executor gets](delegated-context.md) has the details.

## Two steps: prepared and confirmed

The answer of `open` has a `token` if it holds at least one section to remember or [a result that is told only once](#things-that-are-told-only-once). The kernel has then noted what the answer contains but does not count it as received. `ack <token>` confirms it.

| | Who confirms | When |
|---|---|---|
| Command line | The command itself | After the text was printed. If the reader of the pipe is gone, it does not confirm and ends with 1 |
| MCP server | The server | After the answer was written, and [not if the call was cancelled](mcp-server.md) |
| Hook of a plugin | The hook | After its answer was written |
| A program that uses `flowkit.kernel.api.dispatch` | The program, with the command `ack` | When its text has reached the agent |

The first three do not show the token, not even with `--json`. An agent therefore never has to call `ack`.

What a confirmation guarantees:

- It counts exactly the sections and results of that answer. Sections that a [budget](answer-size.md) left out are not among them and come later.
- `{acknowledged: true}` is given once. The same token again, a token of another session or project, and one that was forgotten give `{acknowledged: false}` and change nothing.
- A late confirmation adds what is missing and never replaces a newer text. If the answer with version 2 was confirmed before the one with version 1, version 2 stays.
- At most 256 unconfirmed answers are kept for each session. Older ones are forgotten; their texts come once more.
- A text that is no token is refused with `invalid_delivery`.

<!-- run -->
```sh
flowkit ack 0123456789abcdef0123456789abcdef --session talk
```

<!-- output -->
```
acknowledged: false
```

<!-- run: fails -->
```sh
flowkit ack yes --session talk
```

<!-- output -->
```
error:
  code: invalid_delivery
  message: Expected the token returned with a delivered text.
  details: {}
```

An answer where everything was left out as known, or only a skill was given, has no token.

`ack` also takes the token of an answer of `wait` and `changed`. These answers follow [their own rules](waiting.md) about what counts as told.

## `--full` and `reset`

`--full` answers as if the session had received nothing. The memory stays: what the answer contains is confirmed like any other, and the next call without `--full` leaves it out again. It is for a person who wants to see the whole text, or an agent that misses a part of it.

`reset` forgets the memory of the session, together with the answers that wait for a confirmation. It is for a session whose history was lost: everything comes again at the next `open`.

<!-- run -->
```sh
flowkit reset --session talk
flowkit open robotics.reading.read --session talk | grep '^# '
```

<!-- output -->
```
reset: true
# Working with FlowKit
# Project
# robotics.reading
# Reading list
# robotics.reading.read
...
# Read a source
...
```

`reset` forgets only which texts were received. Everything else that is [kept for the key](session-keys.md) stays. The plugins reset a session by themselves when the environment reports that it was resumed, cleared or compacted, and then give the project entry again; a start or a fork does not reset it.

## Things that are told only once

Some sections report an event and not a state. They are used up in their own way:

- **The result of an operation that a change rule started.** The operation runs once for one text of a file, so its result could not be found out again. It is kept in the project database from the moment it exists, whoever's command caused it, and removed when an answer of `open` that shows it is confirmed, by any session. Until then every `open` of the project or of the instance shows it again. If a budget leaves the section out, it stays for the next entry. A result that nobody confirms is forgotten after 180 days. Only `open` works like this: `check`, `register` and `accept` give the result of the operation they set off in their own answer, once.
- **A notice** about a note that others rely on stands in every entry of its instance until somebody runs [`notices <instance> --ack`](dependents.md). Reading the entry does not remove it, and one session removes it for all.
- **The difference or hint of a change rule** is given at every check until the edit is registered.

## What is not guaranteed

FlowKit knows that a text was written, not that anybody read it. `flowkit open | head` prints the first lines, and the whole answer counts as received; an environment that cuts a long tool result has the same effect. After that `--full` helps.

Two conversations under one key share one memory: what one was told is left out for the other. The [shared key](session-keys.md) of commands without a terminal is such a case, and `open` warns about it.

The result of an operation that a change rule started can be told twice: to two sessions that open at the same moment, or once more when the confirmation comes later than a day. A program that calls `open` through `dispatch` and never confirms gets it every time.

## How to detect a violation

Run `open` for the same skill twice in one session. The second answer must begin with the address of the skill, except for sections whose text differs from the first. Run it with a new key: the project part must be there. It would be a violation if a section was left out that the session never got under this key, or if an answer that nobody confirmed made a later one shorter.
