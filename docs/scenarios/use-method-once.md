# How do I use an extension without connecting it?

Every installed extension can be called once: open `ext:<extension>.<skill>` with `--from` naming the instance you work in. No folder, map or state is created, settings have the defaults of the extension, and the result stays where you work. Connect the extension only when you want it to keep things.

The participant is the agent; you ask it, for example, to read one specification the way the reading list reads. The starting state: the example extension `reading-list` is installed, and only `core` is connected, to `robotics` and `robotics/arm`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
-->

## Find what there is

The entry of an instance lists the installed extensions that can be called from it:

<!-- run -->
```sh
flowkit open robotics.arm | sed -n '/^## Other extensions/,$p'
```

<!-- output -->
```
## Other extensions

Open `ext:<extension>.<skill>` for a single call without an instance, with from `robotics.arm` when it is about this one.

- `ext:reading-list` — Keep a queue of things to read and turn each into a short summary — skills: frame, read, initialize
```

## Call the skill

<!-- run -->
```sh
flowkit open ext:reading-list.read --from robotics.arm --inputs '{source: "https://www.omg.org/spec/DDS/", question: "От чего зависит задержка?"}'
```

<!-- output -->
```
# ext:reading-list.read

Read one source for a question and keep a summary of it

## Brief

From the caller:
...
source: https://www.omg.org/spec/DDS/
question: От чего зависит задержка?
...
mode: human
...
length: normal
...
```

After the brief come the contracts of the brief and the result, and the instructions of the extension. The agent does the job by them and keeps what comes out where it works. The skill speaks of notes of the types `source` and `summary`, which a `core` instance does not have: the answer goes to you, and if it is worth keeping, into an ordinary note of `robotics.arm`. `flowkit brief ext:reading-list.read` shows the contracts without the instructions.

The goal is reached when the agent returns what the outputs of the skill ask for, here `summary` and `answer`, and `flowkit status` lists the same instances as before.

To change a setting for this one call, pass it in the brief: `--inputs '{source: ..., length: short}'`.

## What is missing without an instance

| Missing | What happens |
|---|---|
| State | The skill may mention a queue; there is none. The operation `call ext:reading-list next` answers `found: false` |
| Works | `--work` is refused |
| Folder, map | Nothing is created or registered for the extension |
| Local rules | There is no instance of the extension to have them, and the rules of the instance in `--from` are not added |
| Settings | The defaults of the extension, unless the brief sets them |

<!-- run -->
```sh
flowkit call ext:reading-list next --request-id first
```

<!-- output -->
```
found: false
```

So a job that takes several sessions, or items that wait their turn, need a [connected instance](connect-extension.md).

## If the job turns out to be long

You ask to take the reading as a work, and the agent adds `--work` to the call. It is refused before the agent gets any text:

<!-- run: fails -->
```sh
flowkit open ext:reading-list.read --from robotics.arm --work чтение --inputs '{source: "https://www.omg.org/spec/DDS/"}'
```

<!-- output -->
```
error:
  code: invalid_request
  message: A single call without an instance has no works.
...
```

The work of the job can still be kept by the instance you work in: create it there with [`set`](carry-work.md), and open the skill without `--work`. It can also be handed to [a subagent](hand-work-to-subagent.md): an assignment can be made for `ext:reading-list.read`.

## When the call is not allowed

An instance says which other extensions it can use. If `robotics.arm` had `extensions: none` in its `instance.yaml`, the section above would be absent and the call with `--from robotics.arm` refused:

<!-- run: fails -->
```sh
printf 'format: 1\nextension: core\ndescription: Манипулятор\nextensions: none\n' > robotics/arm/instance.yaml
flowkit open ext:reading-list.read --from robotics.arm --inputs '{source: x}'
```

<!-- output -->
```
error:
  code: not_visible
  message: 'ext:reading-list.read cannot be used from robotics.arm: its instance file does not make reading-list visible.'
...
```

Nothing is changed by the refusal. Changing the list is a decision of the owner ([how](adjust-instance.md), [what visibility covers](../contracts/visibility.md)). Without `--from` the same call works, because only an instance limits what is seen from it; an agent that works for `robotics.arm` keeps `--from`.

A brief that lacks a required field is refused with `schema_validation`, which names the field. An extension with code asks for the approval of that code before its operations run, as in an instance.
