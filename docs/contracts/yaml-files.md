# How does FlowKit read and write its YAML files?

FlowKit reads every YAML file through one strict dialect: UTF-8, one document that is a mapping, unique text keys, no tags of your own, no unknown fields. It writes in two ways. A file that a person edits keeps its comments, quotes, order and indentation; a file that only commands write is written anew in one canonical form each time. Every write replaces the whole file at once, so a reader sees either the old content or the new one and never half of it.

## Who writes which file

| File | Written by commands | By hand | How it is written |
|---|---|---|---|
| [`flowkit.yaml`](flowkit-yaml.md) | [`init`](../reference/commands/project.md#init), [`connect`](../reference/commands/extensions.md#connect), [`disconnect`](../reference/commands/extensions.md#disconnect), [`upgrade`](../reference/commands/extensions.md#upgrade) | yes | edited, comments stay |
| [`instance.yaml`](instance-yaml.md) | `connect`, [`settings`](../reference/commands/settings.md#settings), [`relink`](../reference/commands/notes.md#relink) | yes | edited, comments stay |
| [`config.yaml`](config-yaml.md) | [`config`](../reference/commands/settings.md#config) | yes | edited, comments stay |
| [`map.yaml`](map-yaml.md) | `connect` creates it; the [commands for notes](../reference/commands/notes.md) change it, and so does every command that notices a moved file, such as `check` and `open` | no | canonical |
| [`works.yaml`](works-yaml.md) and the other files of the state and of the archive | [`set`](../reference/commands/state.md#set), [`move`](../reference/commands/state.md#move), [`reopen`](../reference/commands/state.md#reopen), [`open --work`](../reference/commands/context.md#open), [`call`](../reference/commands/work.md#call), `upgrade`, `relink`, and any command that hands a note over to [another instance](notes-changing-instance.md) and corrects the references to it | no | canonical |
| [`extension.yaml`](extension-yaml.md) and [contracts](contract-files.md) | none | the author of the extension | never written by FlowKit |

The last column decides what survives. A comment in `flowkit.yaml` stays. A comment in `map.yaml` is lost with the next change of the map, because the file is rendered from its content. "By hand: no" is not enforced by a lock: you can repair a map or a state file in an editor, and the next command reads what you wrote and refuses it if it breaks the format. Use the commands, because they also check the rules that a file alone cannot show, such as whether the target of a link exists.

`map.yaml` and the files of works are written by one more program: git, when it merges two branches. It does so through the driver that is described in [How does FlowKit merge maps and state of two branches](merging.md).

## What is read

A file has to be all of this, or the command ends with an error and changes nothing:

| Rule | Limit or value | Refused with |
|---|---|---|
| Regular file, reached through no symbolic link. `flowkit.yaml`, `instance.yaml` and the files that they name as text also must have a single hard link | | `invalid_path`; `invalid_project` for `flowkit.yaml` |
| Size | up to 16 MiB (16,777,216 bytes) | `file_too_large` |
| Encoding | UTF-8; a byte order mark at the start is accepted | `invalid_utf8` |
| One document that is a mapping. An empty file is none | | `invalid_yaml` |
| Nesting | up to 100 levels | `invalid_yaml` |
| Values, counting every mapping, list and scalar without the keys | up to 100,000 | `invalid_yaml` |
| Keys | texts, each once in its mapping. `1:` and `true:` are no texts | `invalid_yaml` |
| Merge keys `<<` and tags outside plain YAML, such as `!!python/none` | not supported | `invalid_yaml` |
| Aliases `*name` | read; one that contains itself is refused | `invalid_yaml` |
| No marks of an unfinished git merge, `<<<<<<<` and `>>>>>>>` | | `unresolved_merge` |
| Fields | exactly the known ones | `invalid_fields`; `schema_validation` in `config.yaml` and under `search` of `flowkit.yaml`, `invalid_contract` in a contract |

In a state file these mistakes are reported as `invalid_state`, and a wrong field of a map as `invalid_map`; the code of the table then stands under `reason`. The files of the state and of the archive of works are the exception for emptiness: a missing or empty one holds nothing, and that is no mistake. A missing `map.yaml` is an empty map, and a missing `config.yaml` means that nothing is set.

An error of the dialect names the place: the file, the line and column where they are known, and `pointer`, the way of keys to the value.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && flowkit init
flowkit connect core robotics
```
<!-- file: flowkit.yaml -->
```yaml
format: 2
instances: [robotics]
instances: [robotics, reading]
```
<!-- run: fails -->
```sh
flowkit status
```
<!-- output -->
```
error:
  code: invalid_yaml
  message: 'Invalid YAML: duplicate key ''instances'''
  details:
    source: flowkit.yaml
    pointer: /instances
    line: 3
    column: 1
```

An unknown field is refused, not skipped, because a misspelled field that is silently ignored looks like a setting that does not work. The error lists what is unknown and what is missing.

<!-- file: flowkit.yaml -->
```yaml
format: 2
instance: [robotics]
```
<!-- run: fails -->
```sh
flowkit status
```
<!-- output -->
```
error:
  code: invalid_fields
  message: 'Invalid fields in flowkit.yaml: unknown instance.'
  details:
    field: flowkit.yaml
    unknown:
    - instance
    missing: []
```

One place differs: the field `process` of `extension.yaml` is accepted and ignored. Fields that a newer FlowKit adds are unknown to an older one, so a project that uses them needs the newer program on every machine.

## Which words are not text

Only these unquoted words are something else than text:

| Written | Read as |
|---|---|
| `true`, `false` | a truth value |
| `null`, `~`, nothing at all | no value |
| `12`, `-3`, `1.5`, `2e3` | a number, by the rules of JSON |
| `.nan`, `.inf` | refused with `invalid_yaml` |

All other words are texts: `yes`, `no`, `on`, `off`, `True`, `010`, `0x1F`, `1.0.0`, `2026-12-30`. So a version, a date and a status need no quotes, and `semantic: off` in `config.yaml` is the text `off`. The counter-case is a text that looks like a number: `description: 2026` is refused with `invalid_value` where a text is expected, and `description: "2026"` is right. The version `1.0` without quotes is the number one, `1.0.0` is a text.

The values of [`set`](set-state.md) follow the same table, but need fewer quotes: a value there is plain text unless it is `true`, `false`, `null`, a number, or begins like a list, a mapping or a quoted text. `~` is a text there.

## Editing keeps what a person wrote

A command that changes `flowkit.yaml`, `instance.yaml` or `config.yaml` changes only the fields it is about. Quotes, the order of fields and the comments of everything else stay, and a new line gets the indentation that the file already uses. If the file mixes several indentations, all lines get the first one, and several spaces inside a line become one.

<!-- file: flowkit.yaml -->
```yaml
# Вики о роботах. Правит Дмитрий.
format: 2

instances:
    - robotics      # всё о манипуляторах
description: "Личная вики"
```
<!-- run -->
```sh
flowkit connect core reading
cat flowkit.yaml
```
<!-- output -->
```yaml
# Вики о роботах. Правит Дмитрий.
format: 2

instances:
    - robotics      # всё о манипуляторах
    - reading
description: "Личная вики"
```

A command that removes an entry removes its lines with the comments at their ends and, if the entry has lines below it, those between them. Comments on lines of their own around the entry stay, above and below it, because FlowKit cannot tell what they are about:

<!-- file: flowkit.yaml -->
```yaml
format: 2
instances:
  - robotics
  # Сюда складываем статьи.
  - reading     # очередь чтения

# Поиск только по словам: заметок мало.
search: {semantic: off}
```
<!-- run -->
```sh
flowkit disconnect reading
cat flowkit.yaml
```
<!-- output -->
```yaml
address: reading
path: reading
connected: false
format: 2
instances:
  - robotics
  # Сюда складываем статьи.

# Поиск только по словам: заметок мало.
search: {semantic: off}
```

Delete a line such as the first one yourself when it spoke of the removed entry. A new entry of a list lands below the comment that follows the list, even if that comment was meant for the next field.

The edited text is read again before it is written. It is written only when it means exactly what the command wanted. If it does not, the command ends with `edit_failed` and the file stays as it was. This happens when a value is shared through an alias: in `a: &x {k: 1}` and `b: *x` a change of `a` would change `b` too. Write the value twice, or make the change by hand.

## The canonical form

`map.yaml`, the state and the archive are always written like this:

- UTF-8, letters of any alphabet as they are and not as escapes, one line break at the end of the file;
- one value on a line, two spaces for each level of mappings, the items of a list on the level of their key;
- fields in a fixed order, which the note of each file gives;
- empty values left out, long lines not wrapped, no comments;
- texts that would be read as something else in quotes: `'2026'`, `'true'`. Dates and words such as `off` get quotes too, although FlowKit reads them as texts either way.

Equal content therefore gives an equal file, on any machine, and a difference in git shows only what changed. The other side of this: an edit of such a file by hand that changes only its look disappears with the next command that writes the file.

<!-- run -->
```sh
cat robotics/map.yaml
echo "# Мой комментарий" >> robotics/map.yaml
echo "# Обзор DDS" > robotics/dds.md
flowkit register robotics dds.md --about "Как устроен обмен по DDS"
cat robotics/map.yaml
```
<!-- output -->
```
format: 1
folders: {}
files: {}
...
format: 1
folders: {}
files:
  dds.md:
    id: dds
    type: note
    about: Как устроен обмен по DDS
    edition: 1
    digest: sha256:11234ffe5f4f3550e5d72cdabe5c13d4c35805189ead8b44e6dd61d553908b78
```

## Writing replaces the whole file

A new version goes to a temporary file `.flowkit-write-<32 hex digits>` in the same folder, is flushed to the disk, and then takes the name of the old one in one step. From this follows:

- A program that reads at the same time gets a complete old or a complete new file.
- A command that is killed in the middle leaves the old file. A temporary file may stay behind; it begins with a dot, so it never counts as a note, and you can delete it.
- The permissions of a file that is replaced stay. A new file can be read and written by you alone (`0600`), a new folder is open to you alone (`0700`).
- An editor that has the file open keeps showing the old text until it loads the file again. Save an edit of `flowkit.yaml` before you run a command that changes it.

Commands that change one project wait for each other by the lock `.flowkit/lock`. An editor does not know this lock: if you save a file while a command is between reading and writing it, the later of the two wins. `connect` writes several files one after the other and `flowkit.yaml` last, so after an interruption the folder may have an `instance.yaml` without being connected; the same command run again completes it. What is written together as one change is named in the notes about [upgrades](upgrading-extensions.md) and [changed addresses](changed-addresses.md).

## Names in the files

There are two rules for names, one for those that an extension declares and one for those that a project gives:

| Name | Form | Refused |
|---|---|---|
| In an extension: its id, skills, operations, programs, types, relations, assemblies, routes under `use`, state parts, needs for secrets | a small Latin letter, then small Latin letters, digits, `_`, `-` | `Report`, `1st`, `отчёт` |
| In a project: instances, notes, works, records | a letter of any alphabet or a digit, then letters, digits, `_`, `-` | `мои заметки`, `x.y`, `-a`, `_a` |

Both give `invalid_name`. For the name of an instance, a work or a record the error offers one that would do in `suggestion`. The id of a note has at most 80 characters. A dot is in no name, because it separates the parts of an [address](addresses.md). The names of fields in a [contract](contract-files.md), and so of settings, follow no rule of their own; keep to letters, digits, `_` and `-`, because only such a field can be inserted into a text.

## Text or file

Where a field of `flowkit.yaml` or `instance.yaml` takes "text or file", write either the text itself or a mapping with the single field `file`:

```yaml
rules: Все величины в единицах СИ.
```
```yaml
rules: {file: rules/common.md}
```

A blank text is refused with `invalid_value`, a mapping with another field with `invalid_fields`, a file that does not exist with `missing_file`. The file is read each time it is needed, so an edit of it takes effect at once and nothing has to be registered. Such a file is no note, unless it was registered as one [before the configuration named it](map-yaml.md). Extensions write the same idea a little differently, as a section: see [What may stand in extension.yaml](extension-yaml.md).

## Paths

A path is written with `/` on every system, relative to the folder of the file it stands in. A path in `flowkit.yaml` starts at the root of the project, one in `instance.yaml` in the folder of the instance, one in `extension.yaml` in the folder of the extension.

Some paths have to stay inside: folders of instances, the keys of a map, all files of an extension. They cannot be absolute, contain `..`, a backslash or a control character, and are refused with `invalid_path`. Paths to rules, code, places and working folders may lead out of the project when a person has approved it, and give `path_not_approved` until then. What exactly may be reached is described in [Which paths may FlowKit read and write](paths.md).

## What a refused file stops

How far an error reaches depends on the file, not on its kind:

| File | What stops |
|---|---|
| `flowkit.yaml` | every command that needs the project |
| `instance.yaml` | this instance; the others work on, see [What happens to a project when one instance is broken](broken-instances.md) |
| `map.yaml` | the commands for notes of this instance, with `invalid_map`, or with a code of the dialect such as `invalid_yaml`. Its entry opens and says that the map cannot be read |
| `works.yaml` and other state | the commands for this state part, with `invalid_state`. The entry opens and says that the part is not available |
| `map.yaml` or state with the marks of a git merge | the whole instance, with `unresolved_merge` |
| `extension.yaml` or a contract | all instances of the extension |
| `config.yaml` | `search`, `index` and `config` itself. Opening, notes and works go on |

In no case does FlowKit repair or overwrite a file that it cannot read. Correct it by hand, or take the last good version from git.
