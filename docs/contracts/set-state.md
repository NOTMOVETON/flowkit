# What does flowkit set guarantee?

`flowkit set` changes one target, a work, a record or a document, and either all changes of the command are stored or none. Values are plain text unless they are written as YAML. A command never silently replaces a value that this session has not seen: it is refused with `field_changed`, the error shows the value, and the same command goes through when it is repeated.

The three kinds of parts and their contracts are in [Which kinds of state are there](state-parts.md); what is special about works, such as closing, is in [What rules does a work follow](works.md). The arguments are in the [reference](../reference/commands/state.md#set).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Роборука"
flowkit connect reading-list robotics/reading
-->

<!-- run -->
```sh
flowkit set robotics.arm works.noise title="Почему шумит энкодер" now="Собираю измерения" open+="Какой датчик точнее?"
```

<!-- output -->
```
instance: robotics.arm
target: works.noise
status: created
fields:
  title: Почему шумит энкодер
  status: open
  open:
  - Какой датчик точнее?
  now: Собираю измерения
  updated: '2026-12-31'
```

## The target

The target is `<part>.<name>` for a work or a record and `<part>` for a document. A target that does not exist is created by the first change that gives it a value. The two forms cannot be mixed up: `tools` without a name for a part with records, and `stand.owner` for a document, give `invalid_request` with the right form; a document field stands on the left of the operation: `stand owner=Аня`.

A command changes **one** target. There is no command that changes two records together, so when two records must agree, an [operation](operation-call.md) has to write them: its new state is stored as a whole.

## The operations

One command takes any number of operations, applied from left to right.

| Operation | Effect | Refused |
|---|---|---|
| `field=value` | Replaces the value of the field | `field_changed`, see below |
| `field=` | Clears the field; `field=null` does the same | `field_changed` |
| `field+=item` | Appends one item to a list if it is not in it; creates the list. `+=[a, b]` is one item too, a list in the list | `invalid_value` when the field holds no list, `invalid_request` without an item |
| `field-=item` | Removes the item from a list if it is there. When none is left, a work loses the field, while a record or a document keeps the empty list `[]` | The same |

Items are compared by value and type: `1`, `1.0` and `true` are three different items. In a work only `after`, `open` and `materials` are lists.

A name of a field contains no spaces and no `=`. An argument without `=` is refused with `schema_validation` before anything is read. In a document a name may be a path, `limits.current=2.5`, which creates the mappings on the way; a path through a value that is no mapping gives `invalid_value`, an empty step such as `limits..current` gives `invalid_request`.

## How a value is read

**A value is the text as you typed it.** It is read as YAML only in these cases:

| The value | Example | Stored as |
|---|---|---|
| is `true`, `false` or `null` | `urgent=true` | Truth value; `null` clears |
| is a number | `limits.current=2.5` | Number |
| begins with `[` or `{` | `after=[wiring, firmware]` | List or mapping |
| is quoted as a whole | `now='"42"'` | The text between the quotes |
| is empty or consists of spaces | `question=` | Cleared |

Everything else stays text, also where YAML would see something else: `007`, `~`, `Yes`, `2027-01-05`, `- пункт`, `ток: 2.5`, `` `code` first ``. So a line of prose needs no care, except in the close cases of the next example.

<!-- run: fails -->
```sh
flowkit set robotics.arm works.noise now='[черновик] проверить фильтр'
```

<!-- output -->
```
error:
  code: invalid_yaml
  message: "The value of now begins like a list, a mapping or quoted text but is not valid YAML. If it is plain text, put all of it in quotes. Invalid YAML: expected '<document start>', but found '<scalar>'\n  in \"<unicode string>\", line 1, column 12:\n    [черновик] проверить фильтр\n               ^"
  details:
    field: now
```

The value begins like a list, but is none. FlowKit does not guess: either form of guess would sometimes store something the author did not mean. Quotes inside the value make it text, and the shell needs quotes of its own around them:

<!-- run -->
```sh
flowkit set robotics.arm works.noise now='"[черновик] проверить фильтр"'
```

<!-- output -->
```
instance: robotics.arm
target: works.noise
status: changed
fields:
  now: '[черновик] проверить фильтр'
```

A number where text belongs is refused as well, with the same way out. A record or document follows the types of its contract instead, and there the message comes from the contract (`schema_validation`).

<!-- run: fails -->
```sh
flowkit set robotics.arm works.noise now=42
```

<!-- output -->
```
error:
  code: invalid_value
  message: Expected text in now. Put text that reads as a number, true, false or null in quotes.
  details:
    field: now
```

An agent that calls the command as a tool passes the same strings, without the quotes of a shell.

## All or nothing

FlowKit applies the operations to a copy, checks the whole result, and only then replaces the file. When one operation fails, or the result breaks a rule or a contract, the file stays as it was, and so does everything that depends on it.

<!-- run: fails -->
```sh
flowkit set robotics.arm works.noise now="Есть первый график" status=doing
```

<!-- output -->
```
error:
  code: invalid_value
  message: status must be one of open, active, paused, done, cancelled.
  details:
    field: status
    allowed:
    - open
    - active
    - paused
    - done
    - cancelled
```

<!-- run -->
```sh
flowkit state robotics.arm works.noise.now
```

<!-- output -->
```
instance: robotics.arm
state:
  works.noise.now: '[черновик] проверить фильтр'
```

The changes of one project happen one after another: `set` holds the lock of the project from reading the file to replacing it, so two commands at the same moment cannot lose each other's fields. An interruption leaves the old file or the new one, never a part of one.

## The answer

| Field | Meaning |
|---|---|
| `instance`, `target` | As given |
| `status` | `created`, `changed`, `unchanged`, `closed` (a work that is finished) or `removed` |
| `fields` | After `created` and `closed` all fields of the record; after `changed` and `unchanged` the fields that the command named, with their values now and `null` for one that is empty. Missing after `removed` |
| `file` | Only after `closed`: the file of the archive |
| `cancelled_prerequisites` | Only for works, see [What rules does a work follow](works.md) |
| `open_in_another_session` | This work was touched by another session in the last hours, see [What rules does a work follow](works.md) |

`unchanged` means that every field already had the value it should get. Nothing is written then, so the date `updated` of a work stays too. A repeated command is therefore harmless: `=` stores the same value, `+=` and `-=` find their work done.

<!-- run -->
```sh
flowkit set robotics.arm works.noise open+="Какой датчик точнее?" question=
```

<!-- output -->
```
instance: robotics.arm
target: works.noise
status: unchanged
fields:
  open:
  - Какой датчик точнее?
  question: null
```

## A value that others changed

Every session remembers which value of which field it has been shown. When a command wants to replace a value (`=`, also to clear it) and the stored value is **not empty, not the new value, and not what this session saw last**, the whole command is refused:

<!-- run: fails -->
```sh
flowkit --session second set robotics.arm works.noise now="Меняю подшипник"
```

<!-- output -->
```
error:
  code: field_changed
  message: now changed since this session last saw it. Look at the current value and repeat the command to replace it.
  details:
    field: now
    current: '[черновик] проверить фильтр'
    changed:
      now: '[черновик] проверить фильтр'
```

`field` and `current` name the first such field; `changed` holds all of them with their present values. The error itself counts as showing them. So the way on is to look at the value, decide whether it may go, and repeat the command unchanged:

<!-- run -->
```sh
flowkit --session second set robotics.arm works.noise now="Меняю подшипник"
```

<!-- output -->
```
instance: robotics.arm
target: works.noise
status: changed
fields:
  now: Меняю подшипник
open_in_another_session:
- works.noise
```

If somebody changed the field once more between the two commands, the second is refused as well.

The value also counts as changed when the session **never looked at it**. A session that starts with `set` on a record it does not know gets `field_changed` once. This is no malfunction and needs no `state` before: the error is the look.

What counts as seen:

- a value shown by `state`, or by a text of `open`: the title, `status` and `now` of the works in an overview, the whole record after `open --work`;
- a value this session stored itself, as `fields` of the answer shows it;
- a value in a `field_changed` error;
- what an operation called by this session changed. What an operation read does not count, because the session has not seen it.

Only what was really shown counts. An overview that shortened a long `now`, or a page of `state` that left a record out, has not shown it.

What never leads to `field_changed`:

- `+=` and `-=`: they do not replace what others wrote;
- a field that is empty now, and a field that already has the new value;
- another field of the same record: two sessions that each change their own fields do not disturb each other.

A list or a mapping replaced with `=` is one value: `open=[…]` conflicts when anybody added an item. Use `+=` and `-=` to avoid that.

The memory belongs to the [session key](session-keys.md). `set` needs one and gives `invalid_session` without; `state` works without one but then remembers nothing. FlowKit forgets a value 30 days after the session last saw it; then the session gets `field_changed` once more. That is the safe side: forgetting never lets a change through.

**What this is not.** It is no lock. FlowKit does not reserve a record for a session, does not merge two texts of one field, and cannot see that two changes of different fields contradict each other. A person who edits the YAML file by hand is not asked anything; the next `set` of an agent on that field is.

## Removing a record

`--remove` deletes one record of a `records` part. The session must have seen the **whole** record as it is now; otherwise the answer is `field_changed`, with the record under `current`, and a repetition goes through.

<!-- run -->
```sh
flowkit set robotics.reading queue.kalman title="Фильтр Калмана на пальцах" status=waiting
flowkit set robotics.reading queue.kalman --remove
```

<!-- output -->
```
instance: robotics.reading
target: queue.kalman
status: created
fields:
  title: Фильтр Калмана на пальцах
  status: waiting
instance: robotics.reading
target: queue.kalman
status: removed
```

A second `--remove` gives `unknown_record`. There is no way back except git: FlowKit keeps no removed records. Clearing the last field of a record with `field=` removes it as well, with the same answer.

A work and a document cannot be removed; `--remove` gives `invalid_request`. Finish a work with `status=cancelled`, and clear the fields of a document. `--remove` together with changes, and a command with neither, is `invalid_request` too.

## Reading the state

`flowkit state <instance>` shows all parts that are switched on, `flowkit state <instance> <target>` one part, one record or one field in it. A closed work is found by its name too, but only as a whole: `works.<name>` shows it, `works.<name>.outcome` gives `unknown_record`.

A part with many records comes in pages of 100. `--limit` (up to 1000) and `--offset` choose the page, for each part by itself; `counts` names the parts of which something was left out, with the number of their records. `counts` is absent when everything is shown. A document is always given whole.

<!-- setup
for name in ekf ukf slam; do flowkit set robotics.reading queue.$name title="$name" status=waiting; done
-->

<!-- run -->
```sh
flowkit state robotics.reading queue --limit 1 --offset 1
```

<!-- output -->
```
instance: robotics.reading
state:
  queue:
    ukf:
      title: ukf
      status: waiting
counts:
  queue: 3
```

A name that does not exist gives `unknown_record`, an unknown part `unknown_part` with the known ones, a part that the instance switched off `part_disabled`.

## Errors

After each of these nothing has changed.

| Code | Cause | What to do |
|---|---|---|
| `field_changed` | The value is not what this session last saw | Look at `changed`; repeat to replace |
| `invalid_yaml` | The value begins like YAML and is none | Put all of it in quotes |
| `invalid_value` | A wrong type for a field of a work, an unknown status, `+=` on something that is no list | Follow the message |
| `invalid_request` | A target or operation of the wrong form | Follow the message |
| `schema_validation` | The record or document would break its contract, or a change has no `=` | `pointer` names the place, `constraint` the rule |
| `invalid_fields`, `system_input` | A field that works do not have, or one that FlowKit fills | `known` lists the fields |
| `invalid_name` | A name with other characters than letters, digits, `_` and `-` | Take `suggestion` |
| `unknown_record` | `--remove`, or only clearing, for something that does not exist | Check the name with `state` |
| `unknown_part`, `part_disabled` | No such part, or it is switched off | `known` lists the parts |
| `invalid_state` | The file of the part is damaged | Repair the file; see [Which kinds of state are there](state-parts.md) |
| `invalid_session` | No session key | Pass `--session` or set `FLOWKIT_SESSION` |

Closing a work and starting one have [errors of their own](works.md).
