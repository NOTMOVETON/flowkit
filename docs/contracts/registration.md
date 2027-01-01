# What does registering a note do, and what does it refuse?

`flowkit register <instance> <path>...` brings the map in line with files: a new file gets an entry with a permanent id and edition 1, a changed file gets the next edition and a new checksum, and FlowKit keeps a copy of the text on this machine. All paths of a call are registered or none. It refuses files that never are notes (`ignored_path`), edits that somebody else made and nobody has decided about (`changed_outside`), and values that do not fit. The file itself is never written, moved or deleted.

The neighbours of `register` do one other thing each: `accept` registers an edit of somebody else, `revert` puts the registered text back into the file, `describe` changes what the map says, `forget` takes a note out of the map, `ignore` says which files are no notes.

## A new file, a changed file, an unchanged file

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/обзоры
echo "DDS передаёт сообщения без брокера." > "robotics/обзоры/Обзор DDS.md"
flowkit register robotics "обзоры/Обзор DDS.md" --about "От чего зависит задержка в DDS"
```

<!-- output -->
```
instance: robotics
notes:
- status: new
  path: обзоры/Обзор DDS.md
  id: обзор-dds
  type: note
  about: От чего зависит задержка в DDS
  edition: 1
```

| `status` in the result | Condition | What changes in the map |
|---|---|---|
| `new` | The path is not in the map, and the file is no note that lay elsewhere | A new entry |
| `changed` | The text differs from the registered one | `edition` + 1, new `digest` |
| `accepted` | The same, with `accept` | The same |
| `moved` | The file is a note whose old file is gone | The new path; also `edition` + 1 and the digest when the text differs. `previous_path` names the old one |
| `described` | The text is the same, but `--id`, `--type` or `--about` changed the entry | Those fields. No new edition |
| `unchanged` | Nothing differs | Nothing; the file `map.yaml` is not written |

An edition is a number, and a kept old text is a separate matter: [When is the text of an old edition kept](editions.md). `register` does not write folder descriptions: `обзоры` above still has none.

**The id.** Without `--id` it comes from the file name without its ending: lower case, every run of other characters than letters, digits, `_` and `-` becomes one `-`, at most 80 characters. An id that is taken gets `-2`, `-3` and so on; a name without usable characters gives `note`. An id given with `--id` must have the same form (`invalid_name`) and be free (`id_taken`, with the path that has it). The id never changes when the file is renamed. The edition of a new entry is 1, unless the archive still keeps old editions under this id; then it is the next number after them, so that `id@1` never means two texts.

**The type and the description.** `--type` must be one that [`types`](looking-up-notes.md) lists for the instance (`unknown_type`, with the known ones). Without it a new note is a `note`. `--about` is one line (`invalid_value`); an empty text removes it. For a note that is registered already the fields stay as they are unless they are given.

**The copy.** The registered text goes to `.flowkit/shadow/<address>/<id>`. `revert` and every shown difference need it. A file over 16 MiB is registered by its checksum alone and has no copy.

## Several files and whole folders

Several paths may be given; `--id`, `--about` and `--moved-from` are for one file at a time (`invalid_request`), `--type` is not. Paths are relative to the folder of the instance. If one path is refused, none is registered.

A path may be a folder, and `.` is the whole instance. Every file below it is taken that is not in the map yet and that a check would list or count as unregistered, source code included. Left out are ignored files, FlowKit's own files, files that the configuration names, and nested instances.

<!-- run -->
```sh
echo "MQTT работает через брокера." > robotics/обзоры/mqtt.md
echo "черновик" > robotics/обзоры/build.log
flowkit ignore robotics --add "*.log"
flowkit register robotics .
```

<!-- output -->
```
unchanged: 1
notes:
- status: new
  path: обзоры/mqtt.md
  id: mqtt
  type: note
  edition: 1
```

| Files below the folder | What happens |
|---|---|
| Not in the map | Registered. `--type` applies to them and to no others |
| In the map, unchanged | Counted in `unchanged` |
| In the map, edited by the session | Registered as `changed` |
| In the map, edited outside the session | Left alone and listed under `changed_outside` with `count`, at most 20 `paths` and the `message` that explains the choice |

So a folder never takes an edit that somebody has to decide about, but it is no refusal either: the rest is registered. To know whose edits they are, registering a folder counts as a check of the instance, see [How does FlowKit notice a changed file](change-detection.md). `--id`, `--about`, `--moved-from` and `--force` with a folder are `invalid_request`, because they describe one note or take what is left out on purpose.

## What the result tells

`notes` has one entry for each registered path: `status`, `path`, the fields of the map without the checksum, and what may need work:

| Field | Meaning |
|---|---|
| `unlinked_prose` | Links in the text to notes that the map does not link: `{target, link, line}` |
| `broken_prose` | Links in the text that lead nowhere: `{link, line, reason}`, with the reason `missing` or `ambiguous` |
| `stale_prose` | After a move: notes whose text still leads to the old path, `{note, link, line}` |
| `dependents` | Notes that link to this one: `{note, relation}`, with `pinned` when the link names an edition |

None of these blocks the registration. How links in the text are read is in [What does FlowKit guarantee about links between notes](links.md); who is told of a new edition is in [Who is told when a note changes](dependents.md).

For more than 20 notes the answer has a `summary` with the number of notes for each status, and `notes` holds only those with one of the four fields, the first 20 of them, with `total` when there are more. The number is fixed: `register`, `accept` and `revert` have no `--limit`. A list inside one entry is cut after 20 items, and `<name>_not_shown` counts the rest.

`effects` holds what [change rules](change-rules.md) gave. The search index takes the new text at the same time. Both happen after the map is written, so a failure there does not undo the registration.

## A file that was moved

A file that was only moved is recognized by its checksum: `register` of the new path gives `moved` and keeps id, edition, links and description, as a check would. A file that was moved **and** edited has nothing in common with its note. Name one of the two:

<!-- run -->
```sh
mv robotics/обзоры/mqtt.md robotics/обзоры/Брокеры.md
echo "Подходит для телеметрии." >> robotics/обзоры/Брокеры.md
flowkit register robotics обзоры/Брокеры.md --moved-from обзоры/mqtt.md
```

<!-- output -->
```
- status: moved
  path: обзоры/Брокеры.md
  id: mqtt
  type: note
  edition: 2
  previous_path: обзоры/mqtt.md
```

- `--moved-from <former path>` works while the map still has that path and its file is gone. If the file still exists, or the path was never a note, the new file simply becomes a `new` note, without an error. Look at `status` when it matters.
- `--id <id>` of a note whose file is gone means the same. If that file still exists, the id belongs to it: `id_taken`.
- `--moved-from <address>:<id>` names a note of another instance. Here the condition is strict: a file that still exists is `invalid_request`, an unknown note `not_registered`. What it keeps is in [What does a note keep when it moves to another instance](notes-changing-instance.md).

## What is refused

| Error | Condition | What to do |
|---|---|---|
| `changed_outside` | One of the named notes was edited outside the session | Show the owner the difference; `accept`, `revert` or leave it |
| `ignored_path` | The file never is a note: `flowkit.yaml`, `instance.yaml`, `map.yaml`, anything in the state or archive place, in a nested instance (`owner` names it), a name that begins with a dot, a symbolic link, or a file that the configuration names as rules, replaced text, instructions or template | Nothing makes it a note. In a nested instance register it there |
| `ignored_path` with the advice to use force | A new file matches an `ignore` glob of the map or is ignored by git | `--force`, or change the glob |
| `missing_file` | There is no regular file at the path | Correct the path |
| `invalid_path` | The path is absolute, has `..` or leaves the instance | Write it relative to the instance folder |
| `id_taken`, `invalid_name`, `unknown_type`, `invalid_value` | A given value does not fit | Correct it |
| `id_in_use` | `--id` would rename a note that links or works use | See `describe` below |
| `invalid_map`, `invalid_state` or another code of a damaged file, with its path and `not_checked` | The file came from another instance, or `--id` renames a note, and a map or a file of works somewhere in the project cannot be read, so references to the note might get lost | Repair that file; see [notes that change their instance](notes-changing-instance.md#references-that-cannot-be-corrected) |
| `unknown_instance`, `broken_instance`, `invalid_map`, `project_not_approved` | The instance or its map cannot be used | Follow the message |

After a refusal all maps, state files, archives and copies are as before, also when the file came from another instance, and the same call may be repeated once the cause is gone. Whether a file was ignored matters only for a new one: a note that is in the map stays a note when a glob matches it later or the configuration names it.

<!-- run: fails -->
```sh
flowkit register robotics обзоры/build.log
```

<!-- output -->
```
error:
  code: ignored_path
  message: The map ignores обзоры/build.log. Use force to register it all the same.
  details:
    path: обзоры/build.log
    ignore:
    - '*.log'
```

## Accept and revert

`accept <instance> <note>...` registers edits that were made outside the session. It takes paths and ids, but only of notes that are in the map (`not_registered` for a new file) and no folders. The result is that of `register` with the status `accepted`. It does not require a mark: an unmarked edit may be accepted as well. `accept <instance> <new path> --moved-from <former path or address:id>` is for a note that was moved after the edit; here a former name that is no note with a lost file is `unknown_note`, because then there is nothing the owner could have agreed to.

`revert <instance> <note>...` writes the registered text back into the file, also when the file is missing. Everything written since the registration is lost, the session's own edits too. The entry of the map does not change, so the edition stays.

<!-- run -->
```sh
echo "Случайная правка" > robotics/обзоры/Брокеры.md
rm "robotics/обзоры/Обзор DDS.md"
flowkit revert robotics mqtt обзор-dds
```

<!-- output -->
```
instance: robotics
notes:
- path: обзоры/Брокеры.md
  status: reverted
- path: обзоры/Обзор DDS.md
  status: reverted
```

A note that has its registered text gives `unchanged`. `revert` needs the copy on this machine and uses it only when its checksum is the one in the map. Without it `revert` fails with `no_shadow` and writes none of the named files; then git may have the text, or the owner accepts the present one, or has the note forgotten if the file is gone. A clone of a repository has no copies at first. Each check makes the missing ones for all unchanged notes, so an edit made before the first check on a new machine cannot be reverted.

## Describe

`describe <instance> <note or folder>` changes the map and no file. For a note it takes `--id`, `--type`, `--about` and `--on-change`, for a folder `--about` and `--on-change`; at least one of them (`invalid_request`). It raises no edition, and nobody who relies on the note is told. The path of a note wins over an equal id.

- A folder must exist or be described already, else it is `not_registered`. The folder of the instance itself (`.`) cannot be described; `--id` and `--type` for a folder are `invalid_request`. Its first description needs `--about`. A description may be changed, but not emptied; `forget` removes it.
- `--on-change` takes a [change rule](change-rules.md), and `null` removes it. An operation must exist in the extension of the instance (`invalid_value`, with the known ones).
- `--id` renames a note. It is refused with `id_in_use` while another note, a work or a closed work refers to it, because those references are written with the id; `used_by` names up to 50 of them and `count` all. `id_taken` also covers an id under which the archive keeps old editions of another note.
- `--type` does not look at the links of the note. A link that the new type could not get any more stays, and [`problems`](problems.md) lists it under `unfit_links`.

## Forget

`forget <instance> <note>` removes the entry, the links that start at the note and the copy. The file stays, and `file_exists` says whether there is one. If it lies where notes are kept, the next check lists it as `new`; registering it again gives a new note without the old links and description, whose editions begin at 1 again unless the archive keeps old ones. Delete the file yourself when it shall go, after asking the owner.

<!-- run: fails -->
```sh
flowkit link robotics mqtt based_on обзор-dds
flowkit forget robotics обзор-dds
```

<!-- output -->
```
error:
  code: note_in_use
  message: обзор-dds is used by mqtt (based_on). Remove these references first, with unlink or set <part>.<work> materials-=обзор-dds, or use force to leave them without a note.
  details:
    id: обзор-dds
    used_by:
    - mqtt (based_on)
    count: 1
```

Uses are links of other notes in the whole project and the materials of works and closed works. A link of the note to itself or a link in a text is none. `--force` removes the note all the same and lists them under `still_used_by`; [`problems`](problems.md) shows these references as dangling from then on.

FlowKit can only count the uses it can read. While a map, a file of works or one of closed works anywhere in the project is damaged, `forget` and a new `--id` are refused with the code of that file, such as `invalid_map` or `invalid_state`; the message has its path, and `not_checked` in the details lists all of them. Repair the file first. `forget --force` goes on: it removes the note, lists the uses it could read under `still_used_by`, and names the rest in `not_checked`.

A broken instance stops neither command, because it must not stop the work in the others. Links from its map and materials of its closed works count, its living works cannot be read. The answer names it in `not_checked`; look there after the repair, `problems` lists a material that lost its note under `dead_materials`.

For a described folder `forget` removes the description and its change rule; the notes in it stay registered. The result is `{folder, forgotten: true}`.

## Ignore

`ignore <instance>` shows the globs of files that the map leaves out, `--add` and `--remove` change them.

<!-- run -->
```sh
flowkit ignore robotics --add "build/**" --add "Брокеры.md"
flowkit ignore robotics --remove "Брокеры.md"
```

<!-- output -->
```
instance: robotics
ignore:
- '*.log'
- build/**
- Брокеры.md
still_registered:
- обзоры/Брокеры.md
instance: robotics
ignore:
- '*.log'
- build/**
```

`*` and `?` stay in one folder, `**` crosses folders, `name/` means everything below that folder, and a glob without `/` matches a file name in every folder. A glob is relative to the instance folder; one that begins with `/` or has `.` or `..` as a part could never match and is `invalid_path`. Adding a glob that is there or removing one that is not changes nothing and is no error.

Ignoring says that a file is no *candidate*. It does not take a note out of the map: `still_registered` names the notes that a glob matches, and checks go on comparing them. Use `forget` for those.

## What nobody guarantees

- FlowKit does not know whether the owner has agreed to `accept`, `revert` or `forget`. That an agent asks first is a rule for agents, not a lock.
- Registering is not a backup. FlowKit keeps one copy of the last registered text on this machine and those old editions that something names; history is the business of git.
- With a plugin an agent's edits made with its editing tools are registered by themselves, but only for files that are notes already or lie where notes are kept. Files written by a shell command are not.

The guarantee is broken if a refused call changed a map, the state or the archive of any instance, if `register` wrote into a note file, or if an unchanged file raised an edition. The commands with all arguments are in [the reference](../reference/commands/notes.md#register), and the way with two notes from the beginning is in [How do I write two notes and link them](../scenarios/write-and-link-notes.md).
