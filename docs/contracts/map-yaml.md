# What stands in map.yaml?

`map.yaml` is what FlowKit knows about the notes of one instance. For each registered file it holds a permanent id, a type, one line about the content, the links to other notes, the number of the current edition and a checksum of the registered text. It also describes folders and names the files that are no notes. The notes themselves stay free of all this, see [why notes hold no data of FlowKit](../decisions/clean-notes-and-map.md).

Each instance has one map, in its folder and in git. Commands write it: [`register`, `describe`, `link`, `unlink`, `ignore`, `forget`, `accept` and `relink`](../reference/commands/notes.md). A command that compares the map with the disk, such as `check` or `open`, also writes it when it finds that a file was moved unchanged. `revert` restores the text of a note and leaves the map as it is. [`connect`](connecting.md) creates the map with the first folders that the extension proposes. `flowkit map <address>` lists folders and notes without links and checksums; `flowkit links` shows the links, and `flowkit check` compares the map with the files.

## A complete example

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
flowkit connect core robotics
flowkit connect core robotics/arm --name manipulator
flowkit install ../flowkit/examples/extensions/reading-list
flowkit connect reading-list robotics/reading
mkdir -p robotics/обзоры robotics/arm/решения robotics/arm/firmware robotics/reading/sources robotics/reading/summaries
echo "# Обзор DDS" > "robotics/обзоры/Обзор DDS.md"
echo "# Бюджет задержки" > "robotics/arm/решения/Бюджет задержки.md"
echo "# DDS в роботах" > robotics/reading/sources/dds-paper.md
echo "# Главное о DDS" > robotics/reading/summaries/dds-paper-summary.md
flowkit register robotics "обзоры/Обзор DDS.md"
-->
<!-- run -->
```sh
flowkit ignore robotics.manipulator --add "firmware/**"
flowkit describe robotics.manipulator решения --about "Принятые решения и их причины" --on-change notify
flowkit register robotics.manipulator "решения/Бюджет задержки.md" --about "Сколько времени отводим на обмен"
flowkit link robotics.manipulator бюджет-задержки based_on robotics:обзор-dds@1
cat robotics/arm/map.yaml
```
<!-- output -->
```yaml
...
format: 1
ignore:
- firmware/**
folders:
  решения:
    about: Принятые решения и их причины
    on_change: notify
files:
  решения/Бюджет задержки.md:
    id: бюджет-задержки
    type: note
    about: Сколько времени отводим на обмен
    links:
      based_on:
      - robotics:обзор-dds@1
    edition: 1
    digest: sha256:745d6485df450611c76737f2731f9b089a0a200779a7037fe1bf3046048b4a92
```

## The fields

| Field | Value | Default | Meaning |
|---|---|---|---|
| `format` | the number `1`, required | | Version of the format |
| `ignore` | list of globs | empty | Files that are no notes |
| `folders.<path>.about` | text, one line | none | What belongs into the folder |
| `folders.<path>.on_change` | change rule | none | What happens when a file below the folder changes |
| `files.<path>.id` | id, required | | Permanent name of the note in this instance |
| `files.<path>.type` | name of a type | `note` | A type of the extension, of the instance or of Core. Always written, also when it is `note` |
| `files.<path>.about` | text, one line | none | What the note says |
| `files.<path>.links.<relation>` | list of [references](addresses.md) | none | Links from this note |
| `files.<path>.edition` | whole number from 1, required | | Number of the registered text |
| `files.<path>.digest` | `sha256:` and 64 small hex digits, required | | Checksum of the registered text |
| `files.<path>.on_change` | change rule | none | What happens when this file changes |

A change rule is `notify`, `{hint: <text>}` or `{operation: <name>}`; the last two may have `urgent: true` beside them. Which rule applies when a file, its folder and its type each have one is described in [Which change rule applies to a file](change-rules.md).

### Order and empty values

The file is in the [canonical form](yaml-files.md). `ignore` is written only when it has entries; `folders` and `files` always, as `{}` when they are empty. Files are sorted by path, folders stay in the order in which they were described. The fields of a file come in the order `id`, `type`, `about`, `links`, `edition`, `digest`, `on_change`. A field without a value is left out, and so is a relation without targets. Comments do not survive the next change.

## Paths

A key of `files` or `folders` is the path relative to the folder of the instance, with `/` between its parts, exactly as the file is named on the disk, with capitals and spaces. It cannot start with `./` or `/`, contain `..`, a backslash or a control character, or end with `/`. The folder of the instance itself (`.`) has no entry. What the instance is for stands in the `description` of its [`instance.yaml`](instance-yaml.md).

Files of any kind can be registered, not only Markdown: pictures, tables, PDF. A path with `.secrets` in it is refused even when it was written by hand, because what a map names is given to agents.

## Ids

An id has 1 to 80 characters. It starts with a letter of any alphabet or a digit and goes on with letters, digits, `_` and `-`. It is unique in its instance. Links name a note by its id, so the id stays when the file is moved, renamed or edited, see [why names of notes are permanent](../decisions/permanent-note-names.md).

Without `--id`, `register` derives it from the name of the file: the ending goes, letters become small, everything that is no letter, digit, `_` or `-` becomes one `-`, and `-` and `_` at the ends are dropped. `Бюджет задержки.md` gives `бюджет-задержки`, `v1.2 (draft).md` gives `v1-2-draft`. If the id is taken, the next one gets `-2`, then `-3`. A longer name is cut to 80 characters. If nothing is left of a name, the id is `note`.

## Edition and digest

`edition` starts at 1 and grows by one with every registered change of the text. It starts higher only when the archive still keeps editions of an earlier note under the same id, so that no number is used twice. A move, another type, line or link does not raise it. `digest` is the SHA-256 of the bytes of the file, so a changed line ending counts as a change too. If the file on the disk has another digest, the note is changed and not yet registered, see [How does FlowKit notice a changed file](change-detection.md).

Never raise an edition or write a digest by hand. The map would then claim that a text was registered which FlowKit has never seen: links that name an edition would point to a wrong text, and the change would never be reported. Use `register` after your own edit and `accept` for that of somebody else.

The text itself is not in the map. The current one is the file; an old one is kept in the archive of the instance, as `editions/<id>/<edition>` with the ending of the file, as long as something names it. The details are in [When is the text of an old edition kept](editions.md).

## `ignore`

A glob is relative to the folder of the instance:

| Written | Matches |
|---|---|
| `*` | any characters within one part of the path |
| `?` | one character within one part |
| `**` | any characters, also across `/` |
| `*.log`, `build` (no `/` in it) | files of that name in any folder. `build` does not match a folder `build` |
| `docs/*.tmp` | files directly in `docs` of the instance |
| `build/**` or `build/` | everything below `build` of the instance |
| `**/build/**` | everything below a folder `build` at any depth |

`[abc]`, `{a,b}` and `!` have no special meaning. The command `ignore` refuses a glob that begins with `/` or has `.` or `..` as a part, because it could match nothing.

`ignore` decides which files are offered and registered from now on. A file that is in `files` already stays a note, although a new glob matches it; take it out with `forget`. The other way round, `register --force` registers a file that a glob leaves out.

## Files that are never notes

These are not reported as new files, and `register` refuses them with `ignored_path`. They need no glob:

| Files | Can `--force` register them? |
|---|---|
| `flowkit.yaml`, `instance.yaml`, `map.yaml` and the state and archive of the instance | no |
| Everything in the folder of a connected instance inside this one. It belongs to the map of that instance | no |
| Names that begin with a dot, and everything in such folders: `.git`, `.flowkit`, `.secrets`, `.obsidian` | no |
| Symbolic links | no |
| Files that the configuration names: `instructions` of the project; `rules`, `add`, `replace` and templates of types of any instance | no |
| `instance.yaml`, `map.yaml`, `state` and `archive` in a folder that was an instance and is not connected now | no |
| Files that a glob of the map matches | yes |
| Files that git ignores | yes |

Two exceptions keep what somebody decided earlier. A file that was registered before the configuration named it stays a note. And git's rules do not count for the folder of the instance itself and for folders that the map describes: if the whole instance is ignored by git because it is private, its notes are still notes.

A file whose name cannot be written as a path of a map, because it is not UTF-8 or has a backslash or a control character, is passed over in silence.

## What reading checks and what it does not

Every mistake in the form gives `invalid_map`, with the path of the map and the exact reason. Among them are:

- `format` that is not the number 1, an unknown field, a missing `id`, `edition` or `digest`;
- a path that is not written in the normal form, or lies in `.secrets`;
- an id with other characters, or the same id for two files;
- an edition that is no whole number from 1, or a digest of another form;
- names of types and relations that do not follow the rule for names in an extension, references that do not have the form of one, and a wrong change rule.

Two kinds of mistakes have codes of their own: text that is no valid YAML, such as a key that appears twice (`invalid_yaml`), and the marks of an unfinished git merge (`unresolved_merge`, which disables the whole instance).

<!-- run: fails -->
```sh
echo "# Ещё один обзор" > "robotics/обзоры/ros.md"
sed -i 's/edition: 1/edition: 0/' robotics/map.yaml
flowkit register robotics "обзоры/ros.md"
```
<!-- output -->
```
error:
  code: invalid_map
  message: 'robotics/map.yaml: The edition of обзоры/Обзор DDS.md must be a positive number.'
  details:
    path: robotics/map.yaml
    reason:
      code: invalid_value
      message: The edition of обзоры/Обзор DDS.md must be a positive number.
      details:
        field: обзоры/Обзор DDS.md
```

While a map cannot be read, all commands for the notes of this instance fail like this and write nothing. Its entry still opens, with a line that says why the map cannot be shown. `flowkit status` lists the map under `damaged`, and [`flowkit problems`](problems.md) names it too. Correct the named place, or take the last good version from git. Do not delete the file to get rid of the error: a missing map counts as an empty one, so every note would become a new file, and ids, links and editions would be lost.

Reading checks the form only. It does **not** check that a file exists, that the type or the relation is declared, that the target of a link exists, or that `about` has one line. An extension can lose a type in an upgrade, and a file can be deleted, without making the rest of the map useless. The commands check these things when they write. Afterwards `flowkit problems` finds missing files, lost targets, and types and relations that the extension no longer has.

## When two people change the map

Two branches of git often both add notes to the same map. With the merge driver of FlowKit they are merged by file and field and not by line, see [How does FlowKit merge maps and state of two branches](merging.md). Without it git leaves its marks in the file, and the instance is disabled until they are gone.
