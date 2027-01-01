# How does FlowKit notice a changed file, and whose edit is it?

FlowKit compares the checksum of a file with the one in the map whenever a command asks for it; nothing runs in the background. A file whose bytes differ from the registered text is `changed`. When a session meets an instance for the first time, with a check or with `register`, it takes every such edit for somebody else's: the note gets a mark, and `register` refuses it with `changed_outside` until `accept` or `revert`. Edits that later checks of the same session find are taken for its own and are registered without a question.

A **check** compares all files of one instance with its map. The **mark** is what one session remembers about one note: "this text was changed by somebody else, and nobody has decided yet".

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/обзоры robotics/код
echo "DDS передаёт сообщения без брокера." > robotics/обзоры/dds.md
echo "Опрос датчиков раз в 5 мс." > robotics/датчики.md
flowkit describe robotics обзоры --about "Обзоры технологий"
flowkit register robotics обзоры/dds.md датчики.md
echo "print('stand')" > robotics/код/stand.py
echo "MQTT работает через брокера." > robotics/обзоры/mqtt.md
echo "Проверено на CycloneDDS." >> robotics/обзоры/dds.md
flowkit check robotics --session tomorrow
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 1
  other_unregistered: 1
  changed:
  - path: обзоры/dds.md
    id: dds
    outside: true
  new:
  - обзоры/mqtt.md
```

## When files are compared

| What is called | What is compared | Moves followed | Outside edits marked |
|---|---|---|---|
| `check <instance>` | The instance | yes | yes |
| `check` | Every working instance, each on its own | yes | yes |
| `open <instance>`, `open <instance>.<skill>` | The instance | yes | yes |
| `open` | Every working instance | yes | yes |
| `register <instance> <folder>` | The whole instance, also outside the folder | only into the folder | yes |
| `register <instance> <file>` | The named files | only to the named file | yes, for these notes, if the session has never checked the instance |
| `read <instance> <ref>` | The one note; the whole instance it belongs to when its file is gone | yes | no |
| `note-status <path> --before-edit` | The one file | no | yes, for this note |
| `problems` | The instance, only to report | no | no |

A plugin calls `note-status` before and after each edit that an agent makes with its editing tools, so an edit that arrives in the middle of a session is noticed too. `wait` and `changed` look at single files as well; what they do with an edit is in [What do wait and changed return](waiting.md).

An agent that opens an [assignment](assignments.md) in a session of its own gets no entries and is told nothing about changed files. FlowKit still compares the instance at that moment, if the session has not looked at it before, so that it can tell the edits of the executor from earlier ones. `map`, `links` and `types` do not look at the files at all. They show what is registered.

## The statuses a file can have

| Status | Condition | What an agent does |
|---|---|---|
| `unchanged` | The file has the registered checksum | Nothing |
| `changed` | The checksum differs | Its own edit: `register`. With `outside: true`: ask the owner, then `accept`, `revert` or leave it |
| `missing` | There is no regular file at the path, and no move was recognized | Ask the owner, then restore it with `revert`, or `forget` the note |
| `moved` | The file is gone, and exactly one unregistered file has its checksum | Nothing: the map has the new path already, and the id, edition and links are kept |
| `new` | An unregistered file where notes are kept | `register` |

What the three commands do is in [What does registering a note do](registration.md).

**Bytes decide, not times.** Any file type can be a note, and the checksum is SHA-256 over the raw bytes. Saving a file without a change of its content is no edit. An edit that was undone by hand is `unchanged` again, and its mark goes away. A symbolic link or a folder in the place of a note counts as `missing`.

**A move needs one lost note and one new file.** Within an instance FlowKit pairs a missing note with an unregistered file when no other missing note and no other new file have the same checksum. If you copy a note twice and delete the original, it cannot know which copy is the note: the note stays `missing`, both copies are `new`, and registering one of them decides it. A file that was moved and edited is `missing` and `new` too; name its former path with `--moved-from`. A file that lies in another instance now is reported under `crossed`, see [What does a note keep when it moves to another instance](notes-changing-instance.md).

**A new file is listed only where notes are.** That is: in a folder that the map describes, at any depth; in the same folder as a registered note; or directly in the folder of the instance, unless this is the project root. In the example `обзоры/mqtt.md` is `new`, because `обзоры` is described. `код/stand.py` is not: nothing says that `код` holds notes. Such files are only counted, as `other_unregistered`, and `register` takes them all the same. Files that never are notes, such as `map.yaml`, files that git ignores and nested instances, appear in neither place; the list is in [What stands in map.yaml](map-yaml.md).

## What `check` returns

`instances` has one entry for each instance looked at:

| Field | Value |
|---|---|
| `instance` | Its address |
| `unchanged` | Number of notes with their registered text |
| `other_unregistered` | Number of unregistered files outside the places of notes; absent when there are none |
| `changed` | `{path, id}`, with `outside: true` when the owner has to decide |
| `missing` | `{path, id}` |
| `moved` | `{path, id, previous_path}`, with what its text links to (`unlinked_prose`, `broken_prose`), the notes whose text leads to the old path (`stale_prose`) and the notes that rely on it (`dependents`), as in a result of `register` |
| `new` | Paths |
| `crossed` | `{from, to, path}` of notes that changed their instance |
| `claimed_twice` | Files that two maps have, see [What does flowkit problems report](problems.md) |
| `problem` | `{code, message}` instead of all this, when `check` without an instance meets a map that it cannot read |

Lists without entries are left out. Each list has at most 20 entries when an instance is named and 5 when none is; `--limit` and `--offset` give other parts, and `counts` tells the full sizes as soon as something is left out. `check` without an instance leaves out broken instances, which `status` names; `check` of a broken one fails with `broken_instance`.

`effects` beside `instances` holds what [change rules](change-rules.md) gave for changed files. `not_checked` names damaged files and broken instances, `{instance, problem: {code, message}}`, when something is `missing`, `new` or `crossed`: a missing note or a new file may belong together with something there, and FlowKit [waits with such a note](notes-changing-instance.md#references-that-cannot-be-corrected) until the file can be read.

A check itself writes maps only to follow a move, within the instance or across a border. It never raises an edition, never registers an edit and never touches the file of a note.

## Whose edit it is

FlowKit cannot see who saved a file. It uses the only thing it knows: what the session could have done itself. When a session looks at an instance for the first time, every difference was there before.

1. The first check of an instance in a session marks each `changed` note, except those that the session knows: it has registered them itself before, or `note-status --before-edit` found them unchanged, so the edit that followed is its own.
2. `register` of a file marks it in the same way when the session has never checked the instance. This is no check: notes that it does not name are still looked at for the first time later.
3. `note-status --before-edit` marks the note at any time of the session, because an edit that is there *before* the agent edits is not the one it is about to make.
4. Every other difference is the session's own.

Without a mark nobody is asked. New files are never asked about. An agent that edits a note with its own means, without a plugin, before it has looked at the instance is asked about its own edit as well; a session therefore begins with `open`, which checks.

The mark holds the checksum that was registered at that moment. It stands until one of these happens:

| What happens | Why the mark ends |
|---|---|
| The session accepts the note | The owner has decided |
| Anybody reverts the note | Its file has the registered text again. This clears the mark in all sessions |
| Another text is registered, by any session | The registered checksum is another one, so the mark says nothing about it |
| A later check finds the file unchanged | Somebody undid the edit |

While it stands, `register` of this file fails with `changed_outside`, also after the session has edited the file itself, because the text on disk then holds both edits:

<!-- run: fails -->
```sh
echo "Задержка зависит от QoS." >> robotics/обзоры/dds.md
flowkit register robotics обзоры/dds.md --session tomorrow
```

<!-- output -->
```
error:
  code: changed_outside
  message: 'Not registered, because the text was already changed when you came to it: обзоры/dds.md. Show the owner the difference and ask: `accept robotics dds` keeps the text as it is now, `revert robotics dds` restores the registered text and drops every edit since, or leave it unregistered. If you made the change yourself, for example with a shell command, accept it.'
  details:
    notes:
    - path: обзоры/dds.md
      id: dds
      added: 2
      removed: 0
...
    count: 1
```

Nothing changed: the map has the old edition and the file its text. `details.notes` describes at most 5 notes with the numbers of added and removed lines and the first 40 lines of the difference; `diff_lines_not_shown` counts the rest. `added`, `removed` and `diff` are absent when the texts cannot be compared: this machine has no copy of the registered text, the file is over 16 MiB, or one side is not UTF-8. Repeating `register` gives the same refusal. `accept` takes the text as it is, both edits together:

<!-- run -->
```sh
flowkit accept robotics dds --session tomorrow
echo "Проверено на FastDDS." >> robotics/обзоры/dds.md
flowkit register robotics обзоры/dds.md --session tomorrow
```

<!-- output -->
```
- status: accepted
...
  edition: 2
...
- status: changed
  path: обзоры/dds.md
  id: dds
  type: note
  edition: 3
```

The second edit differs from the first in one condition only: the session had registered the text before it. So it needs nobody.

**The mark belongs to the note, not to the path.** It follows the note when the file is moved, when the id changes and when the note goes to another instance. So `register --moved-from` of a marked note fails with `changed_outside` as well, before anything is handed over, and `accept <instance> <new path> --moved-from <former>` takes the text once the owner has agreed. A check that finds the file of a marked note missing keeps the mark, because the file may have been moved.

**Marks follow a folder that is moved**, if FlowKit [recognizes the move](connecting.md#connecting-a-folder-that-was-moved). If not, the instance is a new one for every session: the next check or `register` asks about everything that is not registered, the session's own edits too.

**Notes with a change rule are never marked.** When a rule applies to a note, by its own entry, its folder or its type, the owner is expected to edit it, and everybody may register the edit. The same edit of the same note without the rule would wait for the owner. Which rule applies is in [Which change rule applies to a file](change-rules.md).

**Marks need a session key.** They are kept for each session apart, in the project database of this machine. A call without a key marks nothing and is refused nothing. A subagent with a key of its own begins with its own first check. A session that has checked, registered and edited nothing for 30 days is forgotten with all its first checks and marks, when any session next checks an instance for the first time; its next check is a first one again. As long as it goes on, nothing of it expires. Deleting `.flowkit/` forgets all of them.

## What a wrapper learns about one file

`note-status <path>` tells what a file is to the project. The path is absolute or relative to the project. It never fails for a file that is no note.

<!-- run -->
```sh
flowkit note-status robotics/обзоры/mqtt.md
flowkit note-status robotics/map.yaml
```

<!-- output -->
```
instance: robotics
path: обзоры/mqtt.md
status: new
candidate: true
instance: null
path: robotics/map.yaml
status: none
candidate: false
```

| Field | Value |
|---|---|
| `instance`, `path` | The instance and the path in it; `instance: null` and the given path for a file that cannot be a note |
| `status` | `none`, `new`, `unchanged`, `changed` or `missing` |
| `id` | Only for a registered note |
| `candidate` | Whether a wrapper may register an edit without asking: true for a registered note and for a file that `check` would list as `new` |
| `outside` | Only with `--before-edit`, when the note has an edit already and no change rule: `path`, `id`, the difference as above, `choices` with the text of the three choices, and `first`, which is false when this session was told already |

`--before-edit` also does three things for a note that is `unchanged`: it makes the copy that `revert` needs, if there is none, removes a mark that no longer holds, and remembers that the next edit is the one of this session.

## The limits of what is noticed

- An edit is noticed when something looks, not when it is made. Two edits between two checks are one difference.
- To avoid reading every file each time, FlowKit keeps size, modification time and change time of each file with its checksum in `.flowkit/digests.json` and reads a file again when one of them differs. A file whose times are less than two seconds old is always read again. Deleting this file costs time and nothing else.
- FlowKit cannot tell a session's own edit from one that the owner made in the middle of the session, unless `note-status --before-edit` was called between them. Without a plugin nobody calls it. Then such an edit is registered as the session's own.
- The reverse mistake is possible too: an edit that the agent made with a shell command shortly before it used its editing tool looks like somebody else's. The message says what to do: `accept` it.
- FlowKit does not check that the owner was asked. `accept` and `revert` are open to agents; that they ask first is a rule of the standard texts, see [What does an agent decide itself](../concepts/who-decides.md).

The guarantee is broken if a `register` succeeds for a note that the same session's first check listed with `outside: true` and that nobody has accepted, reverted or registered since, if a session with a key registers an edit in an instance it has never met without being asked, or if a check raises an edition or writes into a note. The walk through an owner's edit from both sides is [What happens when I edit a note myself](../scenarios/decide-on-outside-edit.md).
