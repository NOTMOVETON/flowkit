# Which change rule applies to a file, and when does it fire?

The rule nearest to the file applies, and only that one: the rule of the file itself, else the rule of the nearest described folder around it, else the rule of its type. It fires each time a new text of the file is taken into the map, and also when a check finds an edit that is not in the map yet. It does not fire for a new description, for a move without an edit, or for what the operation of a rule writes itself. What the rule gave stands under `effects` in the answer of the command that noticed the change. What a rule is for is explained in [What is a change rule, and what is it not](../concepts/change-rule.md).

## A rule has one of three values

| `on_change` | What it gives | `urgent: true` beside it |
|---|---|---|
| `notify` | The difference between the registered text and the present one | not allowed |
| `{hint: <text>}` | The text of the hint | allowed |
| `{operation: <name>}` | The result of an operation of the extension of this instance | allowed |

`urgent` is `true` or `false` and changes only [the last paragraph of the message](events.md) that reaches a bound session. A mapping has exactly one of `hint` and `operation`. Anything else is refused with `invalid_value`, and the map stays as it was.

A rule stands in one of four places:

| Place | Written by | Covers |
|---|---|---|
| `on_change` of a file in `map.yaml` | `flowkit describe <instance> <note> --on-change <rule>` | this file |
| `on_change` of a folder in `map.yaml` | `flowkit describe <instance> <folder> --on-change <rule>` | every file below it, registered or not |
| `on_change` of a type in `instance.yaml` | hand | registered notes of this type in the instance |
| `on_change` of a type in `extension.yaml` | the author of the extension | registered notes of this type in every instance |

`describe` with `--on-change null` removes the rule from that place. A folder needs a description before it can have a rule, so the first call also gives `--about`. The folder of the instance itself cannot have one: `describe <instance> .` answers `not_registered`, and a map with the folder `.` is refused.

An operation has to exist. `describe` refuses an unknown name with `invalid_value` and lists the known ones, `instance.yaml` and `extension.yaml` with such a name do not load (`invalid_instance`, `invalid_manifest`). A name written into `map.yaml` by hand is not checked there: the rule then fires and reports the problem `unknown_operation`.

## The nearest rule wins and replaces the others

In the example the type `source` of the extension `reading-list` has a hint of its own.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
mkdir -p robotics/reading/sources
echo "# Спецификация DDS" > "robotics/reading/sources/Спецификация DDS.md"
flowkit register robotics.reading "sources/Спецификация DDS.md" --type source --id dds
-->

<!-- run -->
```sh
echo "Раздел 2.2.3 описывает QoS." >> "robotics/reading/sources/Спецификация DDS.md"
flowkit check robotics.reading
```

<!-- output -->
```
instances:
- instance: robotics.reading
  unchanged: 0
  changed:
  - path: sources/Спецификация DDS.md
    id: dds
effects:
- instance: robotics.reading
  path: sources/Спецификация DDS.md
  id: dds
  event: found
  edition: 1
  action: hint
  hint: Check that the summaries linked to this source still agree with it.
```

A rule for the folder takes its place. The hint of the type is not added to it:

<!-- run -->
```sh
flowkit describe robotics.reading sources --about "Прочитанные тексты" --on-change '{hint: "Сверь цитаты с новым текстом."}'
flowkit check robotics.reading
```

<!-- output -->
```
...
  action: hint
  hint: Сверь цитаты с новым текстом.
```

And a rule for the file takes the place of that one:

<!-- run -->
```sh
flowkit describe robotics.reading dds --on-change notify
flowkit check robotics.reading
```

<!-- output -->
```
...
  action: notify
  diff: "--- registered/sources/Спецификация DDS.md\n+++ current/sources/Спецификация DDS.md\n@@ -1 +1,2 @@\n # Спецификация DDS\n+Раздел 2.2.3 описывает QoS.\n"
```

The exact order is: the file; then its folder, the folder around that one and so on up to the folder of the instance; then the type of the note, wherever that is declared. What follows from it:

- Rules are never joined. An `urgent: true` of the folder does not count for a file that has a rule of its own.
- A described folder without a rule does not stop the search. A rule of `sources` covers `sources/2026/a.md`, also when `sources/2026` has a description but no rule.
- There is no value for "nothing". `--on-change null` on a file only removes the rule of the file, and the one of the folder counts again. To free one file, move it out of the folder or put rules on files instead of the folder.
- The search ends at the border of the instance. A rule of a folder in `robotics` does not cover files of the instance `robotics.reading`, which has [a map of its own](../concepts/nested-instance.md).
- An unregistered file has no type and no entry, so only the rule of a folder can cover it.

A wrong value changes nothing:

<!-- run: fails -->
```sh
flowkit describe robotics.reading dds --on-change '{operation: refresh}'
```

<!-- output -->
```
error:
  code: invalid_value
  message: reading-list has no operation 'refresh'.
  details:
    field: on_change
    known:
    - next
```

<!-- run: fails -->
```sh
flowkit describe robotics.reading dds --on-change '{hint: "Сверь", urgent: soon}'
```

<!-- output -->
```
error:
  code: invalid_value
  message: Expected true or false in on_change urgent.
...
```

## Five events set a rule off

| `event` | What happened | Noticed by | `edition` in the effect |
|---|---|---|---|
| `new` | A file became a note | `register` | 1, or the next number when old editions of this id are kept |
| `changed` | A new text was registered | `register`, and the plugin after an edit of the agent | the new one |
| `accepted` | A new text was accepted for its owner | `accept`, `wait`, `changed` | the new one |
| `moved` | The file has another path and another text, both registered in one step | `register` with `--moved-from` or `--id`, `accept --moved-from` | the new one |
| `found` | The file has another text than registered, and nobody has registered it | `check`, `read`, `open` of the project, an instance or a skill of it | the registered one, which does not know this text yet |

These do not set a rule off: `describe`, also with another `--type`; `link` and `unlink`; `register` of a file whose text is registered already; a file that only moved; a note that went over [to another instance](notes-changing-instance.md); `revert`; `forget`; a file that is gone. Some of them are still [events for bound sessions](events.md): a move is told, although no rule fires.

Nothing fires while nobody runs a command. FlowKit has no process that watches files. Which command the environment runs when a file is saved is described in [How does a change reach a session that is asleep](../architecture/events.md).

## An edit of a covered file is registered by whoever notices it

With a rule the edit of the owner is expected input. Two consequences:

- `wait` and `changed` register such an edit themselves, as `accepted` and without an author, so it is nobody's own work and every bound session hears of it. It is registered once, by the process that comes first; the rule fires once.
- Such an edit never waits for the owner's decision. `check` does not mark it `outside`, and `register` does not refuse it with `changed_outside`. A file without a rule does: see [How does FlowKit notice a changed file, and whose edit is it](change-detection.md).

`check`, `read` and `open` only look. They fire the rule with `found` and leave the edit unregistered.

A file next to it without a rule shows the border: `wait` and `changed` leave its edit unregistered, and no rule fires.

## An unregistered edit is reported again, but its operation runs once

`notify` and `hint` come with every `check`, `read` and `open` until somebody registers the text or restores the old one with `revert`. An operation costs something and may change things, so it runs once for a text:

| What happened to the operation at `found` | Next check of the same text | Registering the same text |
|---|---|---|
| It ran | nothing | nothing |
| It failed | nothing | runs again |
| It failed with `code_not_approved`, `unknown_operation`, `state_changed`, `secret_missing`, `secret_not_granted` or `invalid_secret` | runs again | runs again |
| Another process is running it now | nothing, the check does not wait | waits, then as above |

The codes in the third row name reasons that go away without an edit of the note. Another text starts anew, and so does the same text when it comes back after another one. FlowKit remembers for 180 days what was done with a text. An operation set off by `register`, `accept`, `wait` or `changed` that fails is not repeated by later checks: the text is registered and no longer `found`. Edit the note or [call the operation](operation-call.md) yourself.

What an operation gave when `open` noticed the edit is kept until an answer of `open` that shows it was confirmed, because it does not run again. See [How does FlowKit avoid telling a session the same twice](delivery.md).

## What stands under `effects`

`effects` is a list, absent when no rule fired. Each entry has `instance`, `path`, `id`, `event`, `edition` and `action`, which is `notify`, `hint` or `operation`, and then:

| `action` | Fields |
|---|---|
| `notify` | `diff`: a unified diff against the registered text. `null` for a new note, for a file above 16 MB, for one that is not UTF-8, and when this machine has no copy of the registered text |
| `hint` | `hint`: the text, without a difference. The answers of [`wait` and `changed`](waiting.md) have the difference beside it |
| `operation` | `operation`: its name; `result` or `problem`; `saved`: the state parts it changed; `registered`, `unregistered`, `changed_meanwhile`: the files it wrote, see below |

`problem` has `code`, `message` and `details` like every error. The command itself still answers `ok: true`, because the change was made before the rule fired: the new edition is in the map also when the operation failed. Read `effects`, not only the exit code.

An entry that has only `problem` is about no rule. It says that the change is saved and that a step after it failed, for example because the project database was locked for too long: notices, events or the rule of this change may be missing, and repeating the command does not make up for them. Look yourself at the notes that rely on the changed one.

`check`, `register` and `accept` show at most 20 effects of `notify` and `hint` and put the number of the others under `effects_not_shown`. Only `check` has `--limit` and `--offset` to see those. Effects of operations are always all there. The entry of an instance shows them completely, 10 of `notify` and `hint` at most; the entry of the project gives each one line.

## An operation of a rule gets the change

It gets the inputs `path`, `id`, `event` and `edition` with the values of the effect. Its input contract has to accept all four, otherwise the effect has the problem `schema_validation`. For a type of an extension `validate` and `install` check this. For a rule in `instance.yaml` or in a map nobody does, so [test it](../scenarios/react-to-changed-note.md) once. Fields with a [setting](../concepts/brief.md) are filled as usual; nothing else is passed.

The code needs [the approval of a person](approvals.md) like every operation. While it runs, the project is not locked: others read, register and change state. What it returns for the state is [joined with their changes](operation-conflicts.md), and when both changed the same field, nothing of it is saved and the problem is `state_changed`.

## What an operation writes sets off no rules

An operation names the files that it wrote under `files` in its answer, relative to the folder of the instance. After it ended FlowKit compares every file that is or could be a note with what it was before the run:

| Changed file | What happens | In the effect |
|---|---|---|
| Named, a registered note, its text was registered before the run, and it still has the text it had right after the end | Registered, new edition, no rule fires | `registered` |
| Named and unchanged since the end, but new, or it had an unregistered edit before the run | Stays unregistered. No rule fires for exactly this text, now or when it is registered | `unregistered` |
| Not named, or saved by somebody after the run ended | Stays as it is and is handled like any other edit; its rule fires at the next check | `changed_meanwhile` |

So an operation can never start itself or another rule, in whatever order the files are written. A new file is left to the agent because it needs a type and a description. A file that is not named may be the work of somebody who was editing at the same moment, so FlowKit never takes it for the operation's. A named file that does not exist is ignored.

A note registered this way has a new edition, and [the notes that rely on it](dependents.md) get their notice as usual. Bound sessions get no report of its own about it; the effect in the report of the note that set the rule off names it.

The operation `refresh` below keeps a list of all reviews in `Список.md` and is set off by the folder `обзоры`:

<!-- setup
E=extensions/index; mkdir -p $E/instructions $E/contracts $E/operations
cat > $E/extension.yaml <<'END'
format: 2
id: index
version: 1.0.0
description: Keep a list of the reviews
requires: {core: ">=1.0"}
entry: order
assemblies:
  order: {file: instructions/order.md}
skills:
  review: {description: Write a review, instructions: [order]}
operations:
  refresh:
    description: Write the list of reviews again
    inputs: contracts/change.yaml
    outputs: contracts/count.yaml
    handler: operations/refresh.py
END
echo "Write reviews into the folder обзоры." > $E/instructions/order.md
-->

<!-- file: extensions/index/contracts/change.yaml -->
```yaml
required: [path, id, event, edition]
properties:
  path: The file that changed
  id: The note
  event: What happened
  edition: {type: integer, description: The edition of the note}
```

<!-- file: extensions/index/contracts/count.yaml -->
```yaml
properties:
  reviews: {type: integer, description: How many reviews there are}
```

<!-- file: extensions/index/operations/refresh.py -->
```python
import json, pathlib, sys

request = json.load(sys.stdin)
folder = pathlib.Path(request["system"]["folder"])
names = sorted(file.stem for file in (folder / "обзоры").glob("*.md"))
(folder / "Список.md").write_text("# Обзоры\n\n" + "".join(f"- {name}\n" for name in names), encoding="utf-8")
json.dump({"result": {"reviews": len(names)}, "files": ["Список.md"]}, sys.stdout)
```

<!-- setup
flowkit approve --path extensions/index
flowkit connect ./extensions/index reviews
mkdir reviews/обзоры
flowkit describe reviews обзоры --about "Обзоры" --on-change '{operation: refresh}'
-->

The first review makes the operation create the list. A new file is not registered for the agent:

<!-- run -->
```sh
echo "# Обзор DDS" > "reviews/обзоры/Обзор DDS.md"
flowkit register reviews "обзоры/Обзор DDS.md"
```

<!-- output -->
```
instance: reviews
notes:
- status: new
  path: обзоры/Обзор DDS.md
  id: обзор-dds
  type: note
  edition: 1
effects:
- instance: reviews
  path: обзоры/Обзор DDS.md
  id: обзор-dds
  event: new
  edition: 1
  action: operation
  operation: refresh
  result:
    reviews: 1
  unregistered:
  - Список.md
```

Once the list is a note, the operation keeps it up to date without anybody's help:

<!-- run -->
```sh
flowkit register reviews Список.md
echo "# Обзор CAN" > "reviews/обзоры/Обзор CAN.md"
flowkit register reviews "обзоры/Обзор CAN.md"
```

<!-- output -->
```
...
  result:
    reviews: 2
  registered:
  - Список.md
```

With an operation that fails, the note is registered all the same:

<!-- run -->
```sh
echo "raise SystemExit('нет места')" > extensions/index/operations/refresh.py
echo "Шина на 1 Мбит/с." >> "reviews/обзоры/Обзор CAN.md"
flowkit register reviews "обзоры/Обзор CAN.md"
```

<!-- output -->
```
instance: reviews
notes:
- status: changed
...
  edition: 2
effects:
...
  operation: refresh
  problem:
    code: handler_failed
...
```

## What would show that the contract is broken

- A file with its own `notify` shows the hint of its folder or type.
- `check` runs an operation a second time for a text that nobody touched, although the first run ended well.
- The list `Список.md` above is registered by the run and a rule of its own fires for it.
- Another session saved a note while an operation ran, and the note has a new edition although the operation did not name it.
