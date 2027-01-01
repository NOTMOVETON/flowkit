# Which kinds of state are there, and what can each do?

There are three kinds: `works`, a list of works that open, follow one another and close; `records`, a list of records with fields that the extension declares; and `document`, one mapping with a contract of its own. An extension declares under `state` which parts its instances have. Each part of an instance is one YAML file, everybody changes it with [`flowkit set`](set-state.md), and git merges it by field.

What belongs into the state at all, and what into a note, is explained in [What belongs into the state, and what into a note?](../concepts/state.md).

## What each kind can do

| | `works` | `records` | `document` |
|---|---|---|---|
| Content | Records by name | Records by name | One mapping |
| Who describes the fields | FlowKit; the extension may add fields | The contract file of the extension | The contract file of the extension |
| Target of `set` | `works.<name>` | `<part>.<name>` | `<part>` |
| Dotted path to a nested field | No | No | Yes: `limits.current=2.5` |
| Delete a whole record | No, a work is closed or cancelled | `--remove` | No, fields are cleared |
| Finished entries | Move to the archive, `reopen` brings them back | Stay until somebody removes them | None |
| Order | The order of the queue, changed by `move` | The order of creation | None |
| References to notes that FlowKit checks | `materials` | None | None |
| Shown when an agent opens the instance | The living works | No | No |
| Opened with a skill by `open --work` | Yes | No | No |
| Merged in git | By work and field | By record and field | By field, nested mappings key by key |

A `document` or a `records` part may hold a value that looks like the id of a note. FlowKit does not check it, does not protect the note and does not follow the note when it is renamed. When a reference matters, keep it in `materials` of a work or as a link between notes.

An agent that opens the instance sees works only. It gets a `records` or `document` part when it runs [`state`](../reference/commands/state.md#state), or when the extension puts the part into a text with a placeholder ([What does an agent get when it opens a skill?](skill-text.md)).

## How an extension declares a part

The keys below `state` in `extension.yaml` are the names of the parts. A name consists of lowercase Latin letters, digits, `_` and `-` and begins with a letter.

```yaml
state:
  works: core.works
  stand:
    kind: document
    schema: contracts/stand.yaml
  tools:
    kind: records
    fields: contracts/tool.yaml
    file: tools/list.yaml
```

| Declaration | Meaning |
|---|---|
| `<part>: core.works` | A list of works. The rules and the fields come from Core |
| `<part>: {include: core.works, fields: {<name>: <description>}}` | The same, with further fields in every work. A description is a line of text; the value of such a field may be anything |
| `<part>: {kind: records, fields: <file>}` | Records. `<file>` is a [contract file](contract-files.md) for one record |
| `<part>: {kind: document, schema: <file>}` | One document. `<file>` is a contract file for the whole of it |
| `file: <path>` | Only for `records` and `document`: the name of the file below the state folder of an instance. The default is `<part>.yaml` |

Every extension that has works includes them from Core, so all works of a project follow one set of rules. A manifest that breaks these rules is not accepted, and [`validate`](../reference/commands/extensions.md#validate), `install` and `connect` say why:

| Declaration | Code and message |
|---|---|
| `kind: works` outside Core | `invalid_manifest`: Include a part of the kind works as core.works. |
| Another name than `core.works` under `include` | `invalid_manifest`: … can only include core.works. |
| An unknown kind | `invalid_manifest`: … needs a kind: works, records, document. |
| Two parts with the same file | `invalid_manifest`: … needs a file of its own. |
| `file` beside `include` | `invalid_fields`, with `unknown: [file]` |
| `records` without `fields`, `document` without `schema` | `invalid_fields`, with the name under `missing` |

The file of an included list of works is always `works.yaml`, whatever the part is called. It follows that an extension has at most one such part: a second one would need the same file.

## An example with all three

The extension `lab` keeps the state of a test stand. Its folder lies in the project, so it works [without being installed](../concepts/working-mode.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/contracts
echo "Измерь ток и запиши его." > lab/measure.md
-->

<!-- file: lab/extension.yaml -->
```yaml
format: 2
id: lab
version: 1.0.0
description: Испытательный стенд
skills:
  measure: {description: Измерить ток привода, instructions: measure.md}
state:
  works:
    include: core.works
    fields: {risk: Что может сломаться}
  stand: {kind: document, schema: contracts/stand.yaml}
  tools: {kind: records, fields: contracts/tool.yaml, file: tools/list.yaml}
```

<!-- file: lab/contracts/stand.yaml -->
```yaml
properties:
  owner: Кто отвечает за стенд
  modes: {type: array, items: {type: string}}
  limits:
    type: object
    additionalProperties: false
    properties: {current: {type: number}, voltage: {type: number}}
```

<!-- file: lab/contracts/tool.yaml -->
```yaml
required: [title]
properties:
  title: Название
  place: Где лежит
  bought: Дата покупки
```

<!-- run -->
```sh
flowkit connect ./lab robotics/lab
flowkit set robotics.lab works.zero title="Настроить ноль" risk="Датчик уйдёт в упор"
flowkit set robotics.lab stand owner="Аня" limits.current=2.5 limits.voltage=24
flowkit set robotics.lab tools.паяльник title="Паяльник" bought=2026-05-01
flowkit state robotics.lab
```

<!-- output -->
```
...
state:
  works:
    zero:
      title: Настроить ноль
      status: open
      updated: '2026-12-31'
      risk: Датчик уйдёт в упор
  stand:
    owner: Аня
    limits:
      current: 2.5
      voltage: 24
  tools:
    паяльник:
      title: Паяльник
      bought: '2026-05-01'
```

Three files appear, each when its part gets its first content:

<!-- run -->
```sh
cd robotics/lab/state && find . -type f | sort && cat tools/list.yaml && cd ~/wiki
```

<!-- output -->
```
./stand.yaml
./tools/list.yaml
./works.yaml
паяльник:
  title: Паяльник
  bought: '2026-05-01'
```

## The files

The files lie in the state folder of the instance: `state/` inside it, unless [`places` in `instance.yaml`](instance-yaml.md) names another. Closed works lie in `works.yaml` of the archive folder. The fields of `works.yaml` and of its archive are listed in [What stands in works.yaml](works-yaml.md).

- An absent or empty file is an empty part, and an absent or empty archive holds no closed works. FlowKit creates the file with the first change and does not delete it when the part becomes empty again.
- The records of a `records` part are the top level of the file, without a wrapping key; a document is the file itself.
- The fields of a record are written in the order of its contract, whatever the order of the change was. A document keeps the order in which its fields came.
- A file is written whole or not at all, in one canonical form; the limits of size and depth are in [How does FlowKit read and write its YAML files?](yaml-files.md).
- You may edit a file by hand. FlowKit reads it anew with the next command and has no copy that could contradict it.

The name of a record or a work may use letters of any alphabet, digits, `_` and `-`, and begins with a letter or a digit. Other names are refused with `invalid_name`, and `suggestion` in the error holds a similar name that would do:

<!-- run: fails -->
```sh
flowkit set robotics.lab tools."старый паяльник" title="Паяльник"
```

<!-- output -->
```
error:
  code: invalid_name
  message: Use letters, digits, '_' and '-' for record name, not 'старый паяльник'; 'старый-паяльник' would do.
  details:
    field: record name
    suggestion: старый-паяльник
```

## When a contract is checked

FlowKit checks the content of a part against its contract **when somebody changes it**, through `set` or through the result of an operation:

- In `records`, `set` checks the record it changes and no other record of the file. When an operation returns the part, all its records are checked, so one that is invalid from before makes the answer of the operation fail.
- In `document`, the whole document is checked after the change.
- In `works`, the changed work is checked against the [rules of works](works.md); a field that `fields` of the declaration adds takes any value. When an operation returns the part, the form of all works is checked, and the name of every new work and every `parent` and `after` that it changed.

The new content has to be valid as a whole, so a record that lacks a required field is not created, and a wrong value changes nothing:

<!-- run: fails -->
```sh
flowkit set robotics.lab tools.клещи place="Верхний ящик"
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'tools.клещи: ''title'' is a required property'
  details:
    label: tools.клещи
    pointer: ''
    constraint: required
```

<!-- run: fails -->
```sh
flowkit set robotics.lab stand limits.current="много"
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'stand/limits/current: ''много'' is not of type ''number'''
  details:
    label: stand
    pointer: /limits/current
    constraint: type
```

A field without a rule in its contract that takes nested values can be given only as a whole in a record: `limits={current: 2.5}`. `limits.current=2.5` is a path only in a document; in a record it is the name of a field with a dot in it, which a contract normally does not know.

**Reading checks less in `records` and `document`.** A record that was edited by hand and breaks its contract is still shown and still given to operations. It is refused with the next change of the same record. An extension must therefore not take for granted that everything in the state is valid when somebody edits files by hand, and a new version whose contract is stricter has to bring old records along with a [migration](upgrading-extensions.md).

`works` is stricter, because the rules of works rely on its form: one work with an unknown field, a wrong status or no title makes the whole part unreadable, as described under "A damaged file" below.

**Clearing the last field of a record removes the record**, also when the contract has required fields: nothing is left that could be invalid. An empty document stays an empty document, and a nested mapping whose last key was cleared stays as `{}`.

## A damaged file

A file that is not readable YAML, whose top level or records are no mappings, or a `works.yaml` with a work of the wrong form, gives `invalid_state` with `path` and `reason`. FlowKit leaves the file as it is and refuses to change the part until somebody repairs it. The other parts and the skills of the instance go on working, and the overview says "Not available" where the works would stand. Notes can be read and registered. But FlowKit cannot tell which notes the works name, so while **any** such file in the project is damaged, some commands suffer for all instances:

| Command | Effect |
|---|---|
| `forget` without `--force`, and `describe` with a new `--id` | Refused with `invalid_state` ([What does registering a note do](registration.md)) |
| `relink` | Refused with `invalid_state` ([changed addresses](changed-addresses.md)) |
| `disconnect --merge-into-parent` | Refused with `invalid_state` ([notes that change their instance](notes-changing-instance.md)) |
| `connect` of a folder with notes of the instance around it | The folder is connected, but the notes are not handed over; the answer has `transfer_problem` |
| `check` | Does not follow a note into another instance before the repair, and names the file in `not_checked` ([notes that change their instance](notes-changing-instance.md#references-that-cannot-be-corrected)) |
| `problems` | Names the file under `damaged_state` of its instance and in `not_checked`, and reports everything else ([problems](problems.md#what-could-not-be-looked-at)) |

A damaged file of **closed** works leaves the living ones readable, in `state` and in the overview, but none of them can be changed: every change looks into the archive.

<!-- run: fails -->
```sh
cp robotics/lab/state/stand.yaml ~/stand.yaml
printf -- '- Аня\n- 24\n' > robotics/lab/state/stand.yaml
flowkit set robotics.lab stand owner="Борис"
```

<!-- output -->
```
error:
  code: invalid_state
  message: '/home/you/wiki/robotics/lab/state/stand.yaml: Expected a mapping.'
  details:
    path: /home/you/wiki/robotics/lab/state/stand.yaml
    reason:
      code: invalid_value
      message: Expected a mapping.
      details: {}
```

<!-- run -->
```sh
cat robotics/lab/state/stand.yaml
cp ~/stand.yaml robotics/lab/state/stand.yaml
flowkit set robotics.lab stand owner="Борис"
```

<!-- output -->
```
- Аня
- 24
instance: robotics.lab
target: stand
status: changed
fields:
  owner: Борис
```

One damage is different: the marks of an unfinished git merge in a map or state file make the whole instance unavailable, see [How does FlowKit merge maps and state of two branches?](merging.md).

## A part that an instance does not want

`state: {<part>: false}` in `instance.yaml` switches a part off for one instance.

<!-- run: fails -->
```sh
printf 'state: {tools: false}\n' >> robotics/lab/instance.yaml
flowkit set robotics.lab tools.клещи title="Клещи"
```

<!-- output -->
```
error:
  code: part_disabled
  message: robotics.lab has switched the state part tools off.
  details:
    part: tools
```

A part that is switched off

- is not shown by `state` or in the overview, and is not given to operations; an operation that returns it is refused with `part_disabled`;
- keeps its file, and `state: {tools: true}` or removing the line brings everything back;
- still protects notes: a note that a work in it names under `materials` cannot be given another id, and the editions its closed works need are kept;
- still takes part in a migration to a new version of the extension;
- is left out of the list of files for the [git driver](merging.md).

`part_disabled` differs from `unknown_part`, which means that the extension has no such part; `known` in that error lists the parts that are switched on.

## Which kind fits

Ask whether the thing ends. A task that somebody starts and finishes is a work: it gets order, an archive and a place in the overview for nothing. A thing that has fields and exists until it is deleted, such as a tool, a book in a queue or a device, is a record. A thing of which there is exactly one per instance, such as the limits of a stand, is a document.

A close counter-case is the queue of the example extension `reading-list`: its sources have a `status` with the value `read`, so they look like works. They are records, because a read source stays in the queue as a fact with its summary, nothing waits for it, and the method wants other values of `status` than a work has.

When none of the three fits, a kernel can get another kind; that is a change of FlowKit, described in [How do I add a kind of state?](../scenarios/add-state-kind.md).
