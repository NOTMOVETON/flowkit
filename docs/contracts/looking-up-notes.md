# What do read, map, types and links return?

`flowkit read <instance> <ref>` turns a reference into the file to open and says whether the file still has its registered text. `flowkit map <instance>` lists the described folders and the registered notes. `flowkit types <instance>` lists the note types and relations that may be used there. `flowkit links <instance> <ref>` lists a note's links in both directions. None of them gives the text of a note: they give paths, and the reader opens the file. None of them raises an edition.

To find a note by what it says, use [`search`](search.md); these four answer when you know the instance or the reference.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
mkdir -p robotics/обзоры/сети
echo "DDS передаёт сообщения без брокера." > robotics/обзоры/dds.md
echo "CAN в стенде." > robotics/обзоры/сети/can.md
echo "На обмен отводим 4 мс." > robotics/arm/бюджет.md
flowkit describe robotics обзоры --about "Обзоры технологий"
flowkit register robotics обзоры/dds.md --about "Обзор DDS"
flowkit register robotics обзоры/сети/can.md
flowkit register robotics.arm бюджет.md
flowkit read robotics.arm robotics:dds
```

<!-- output -->
```
ref: robotics:dds
instance: robotics
path: обзоры/dds.md
status: unchanged
id: dds
type: note
about: Обзор DDS
edition: 1
file: /home/you/wiki/robotics/обзоры/dds.md
```

## `read` finds the file of a note

The instance is the one you work in; it decides what a reference without an address means and which other instances may be named. The reference has the form `[address:]id[@edition]`, see [How are instances and notes named](addresses.md). A path is not accepted here, unlike in `register`, `describe` or `link`.

| Field | Value |
|---|---|
| `ref` | The reference as it is written in the instance you named |
| `instance` | The instance that owns the note |
| `path` | The path of the note in that instance |
| `status` | `unchanged`, `changed`, `missing` or `moved`; see below |
| `id`, `type`, `about`, `links`, `edition`, `on_change` | The entry of the map; empty fields are left out. The references in `links` look as in the instance that owns the note |
| `current_edition` | Only for a reference with `@N`: the edition in the map, while `edition` is then N |
| `archived: true` | `file` is a kept text from the archive |
| `copy: true` | `file` is the copy of the registered text on this machine |
| `file` | The absolute path to open; absent when there is nothing to open |
| `effects` | What [change rules](change-rules.md) gave, if the call found an edit |

`read` compares the file with the map before it answers. If the file is gone, it checks the whole instance; a note that was only moved is found, the map gets the new path, and the status is `moved`. The next call says `unchanged`. A note whose file went to another instance is `missing` here until a [check](notes-changing-instance.md) hands it over. It does not decide whose edit a `changed` file has: only the checks listed in [How does FlowKit notice a changed file](change-detection.md) do.

Which file the answer names depends on two things:

| Reference | File on disk | `file` |
|---|---|---|
| `dds` | Unchanged, changed or moved | The file of the note, with the edit if there is one |
| `dds` | Missing | Absent; ask the owner, or `revert` it |
| `dds@N`, and N is kept in the archive | Any | The archived text, `archived: true` |
| `dds@N`, N is the current edition and not archived | Unchanged | The file of the note |
| `dds@N`, N is the current edition and not archived | Changed or missing | The copy of the registered text, `copy: true` |
| `dds@N`, N is the current edition and not archived | Changed or missing, and this machine has no copy | Error `edition_unavailable` |
| `dds@N`, any other N | Any | Error `edition_unavailable` |

So a reference with an edition always gives exactly the text of this edition, and one without gives what stands in the file now. The two differ as soon as somebody edits the file:

<!-- run -->
```sh
echo "Проверить на стенде." >> robotics/обзоры/dds.md
flowkit read robotics dds
flowkit read robotics dds@1
```

<!-- output -->
```
...
status: changed
...
edition: 1
file: /home/you/wiki/robotics/обзоры/dds.md
...
status: changed
...
edition: 1
current_edition: 1
copy: true
file: /home/you/wiki/.flowkit/shadow/robotics/dds
```

Never edit a file named with `archived` or `copy`. The first is the only text of an old edition, the second is what `revert` writes back.

| Error | Condition | What to do |
|---|---|---|
| `invalid_note_reference` | The reference is malformed, for example a path or text with spaces | Take the id from `map` or `search` |
| `unknown_note` | The instance has no note with this id | The same; `problems` shows whether an address changed |
| `unknown_instance`, `broken_instance` | The address leads to no instance, or to a disabled one | `status` lists the addresses and what is broken |
| `not_visible` | The instance may not use notes of that extension | See [Which other extensions and notes can an instance use](visibility.md) |
| `edition_unavailable` | The text of this edition is not kept | See [When is the text of an old edition kept](editions.md) |

<!-- run: fails -->
```sh
flowkit read robotics.arm dds
```

<!-- output -->
```
error:
  code: unknown_note
  message: robotics.arm has no note with the id 'dds'.
  details:
    reference: dds
    address: robotics.arm
```

The same id, asked for from the instance around it, was found above. Lying inside `robotics` does not make its notes local.

## `map` lists what is registered

`map <instance> [<folder>] [--type <type>]` reads the map and nothing else. It does not look at the files, so it cannot say that one was edited or is gone.

<!-- run -->
```sh
flowkit map robotics обзоры
```

<!-- output -->
```
instance: robotics
folder: robotics/обзоры
folders:
- path: обзоры
  about: Обзоры технологий
  files: 2
files:
- path: обзоры/dds.md
  id: dds
  type: note
  about: Обзор DDS
  edition: 1
- path: обзоры/сети/can.md
  id: can
  type: note
  edition: 1
```

| Field | Value |
|---|---|
| `folder` | The folder looked at, relative to the project |
| `folders` | Every described folder at or below it: `path`, `about`, `on_change`, and in `files` the number of registered notes below it at any depth. A folder without a description, such as `обзоры/сети`, is not listed |
| `files` | The notes at or below it, sorted by path: `path`, `id`, `type`, `about`, `edition`, `on_change`. Links are left out; `links` shows them |
| `total` | The number of notes that fit, when not all are shown |

At most 100 notes are given; `--limit` (up to 1000) and `--offset` give other parts, see [What does every command answer](command-answers.md). `--type` keeps only the notes of one type, by its short name; folders are listed all the same, with their full counts. A folder or a type that does not occur gives empty lists and no error. The file paths are relative to the instance, so they fit `register`, `describe` and `link` as they are. Notes of nested instances are not included: they have their own maps.

The complete entries, with links and checksums, stand in `map.yaml` itself: [What stands in map.yaml](map-yaml.md). You may read that file; change it only with commands.

## `types` lists the words for `--type` and `link`

`types <instance>` gives the types of Core, then those of the instance's extension, then the instance's own, and the relations of Core and of the extension.

<!-- run -->
```sh
flowkit types robotics
```

<!-- output -->
```
instance: robotics
types:
- name: note
  defined_by: core
  description: The answer to one question, linked to the notes it relies on
  when: Something is worth keeping and no other type of the instance fits it better
...
relations:
- name: based_on
  defined_by: core
  description: The source uses the target as evidence, as a decision or as earlier content. From the conclusion to its ground.
...
- name: about
  defined_by: core
  description: The target is a main subject of the source. From the text to its subject.
```

| Field of a type | Value |
|---|---|
| `name` | What `--type` takes. `<defined_by>.<name>` is accepted too and stored as the short name |
| `defined_by` | `core`, the id of the extension, or `instance` for a type from `instance.yaml` |
| `description`, `when` | What such a note is, and when to choose it |
| `template` | The absolute path of a file to begin with. Nothing copies it by itself |
| `on_change` | The [change rule](change-rules.md) that all notes of the type have, unless a folder or the note has its own |

| Field of a relation | Value |
|---|---|
| `name`, `defined_by`, `description` | The description says what the link claims and in which direction it reads |
| `from`, `to` | The types that may stand on each side, as `<defined_by>.<name>`; absent when any may |

A link to a note in an instance of another extension may also use the relations of that extension. `types` of your own instance does not show them; ask `types` with the address of the other one. All rules for linking are in [What does FlowKit guarantee about links between notes](links.md), which also describes the answer of `links`.

An entry of the map may have a type that the list does not contain, because the note came from another instance or the extension dropped the type in a new version. Such a note is read, edited and linked as before; it only has no rule and no template, and no relation that is limited to certain types fits it.

The guarantee is broken if `read` names a file whose bytes are not those of the edition it was asked for, if a reference without an edition gives an archived text, or if `map` lists something that is not in `map.yaml`. All arguments are in [the reference](../reference/commands/notes.md#read).
