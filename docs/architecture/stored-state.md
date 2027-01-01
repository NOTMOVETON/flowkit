# Where is what stored, and what survives when it is lost?

Everything that people and agents have written lies as ordinary files in the project and belongs into git: the notes, their maps, the state of works and records, the archive, `flowkit.yaml` and each `instance.yaml`. The folder `.flowkit/` beside them is the memory of this one machine. Nothing in it is a source of truth for a note or a work, and FlowKit goes on without it. But it is not worthless either: running conversations, assignments and the text a note had before its last edit live only there.

Which files a project has in detail is in [Which folders and files does FlowKit use, and what goes into git?](../contracts/folders-and-files.md) This note is about which of them is the original, who writes it, and what a loss costs.

## Originals

| File | What it decides | Written by |
|---|---|---|
| The notes | Their text | anybody, with any editor |
| `map.yaml` of an instance | Which files are notes, their ids, types, descriptions, links, editions and the digest of the registered text | `storage/register.py`, `storage/links.py`, `storage/describe.py` |
| `state/<part>.yaml` | Works, records, documents | `state/service.py`, through `set` and operations |
| `archive/` | Closed works, and editions that a link is pinned to | `state/closing.py`, `storage/archive.py` |
| `instance.yaml` | The extension of the folder, settings, local rules | `connect`, `settings`, the owner |
| `flowkit.yaml` | The extensions and their versions, the connected folders | `connect`, `upgrade`, the owner |

These files are read again for each command. There is no copy in a database that could disagree with them, so an edit by hand or a `git pull` takes effect with the next command and needs no import.

Two kinds of originals do not go into git. Secrets lie in `.secrets/` or with the user, and no other place has them. Approvals, installed extensions and settings lie in the folders of the user, outside every project, so that a project cannot approve itself: [Where do approvals lie, and why outside the project?](../decisions/approvals-outside-the-project.md)

## The memory of the machine

| Place in `.flowkit/` | Content | Can it be made again? |
|---|---|---|
| `maps.json` | The parsed maps with the digests of their files | Yes, at once |
| `digests.json` | Digests of files with their size and times, so that `check` need not read all of them | Yes, by reading the files |
| `index/` | Search index and vectors | Yes. Words take a moment, vectors may take minutes |
| `shadow/<address>/<id>` | The text of each note as it was registered last | Only for notes whose file is unedited. The text before an edit is gone, unless git has it |
| `signals/` | One small file for each session, changed when there is news | Yes, it has no content |
| `lock`, `store.lock`, `tasks/` | Locks | Yes |
| `store.sqlite3` | What sessions and FlowKit remember, below | No |

The database is one file, but it has no common owner. Each area declares its own tables with a version, in the module that uses them, and brings them up to date when it opens them (`io/store.py`). An area never reads the tables of another one.

| Tables | Module | What is lost with them |
|---|---|---|
| `delivery` | `sessions/delivery.py` | Which texts a session has. They are given once more |
| `assignments`, `attachments` | `sessions/assignments.py`, `attachments.py` | Open assignments and their results. The executor cannot hand in any more |
| `receipts` | `sessions/receipts.py` | That a request was already carried out. A repeated `call` would run again |
| `notices` | `sessions/notices.py` | Notices that a material of a note has changed |
| `outside` | `sessions/outside.py` | Which edits count as somebody else's |
| `homes` | `sessions/homes.py` | By which notes a moved folder is recognized |
| `state` | `state/memory.py` | Which fields a session has seen, and who is at which work |
| `following`, `changes`, `noticed`, `works` | `hooks/` | What a session is bound to, and events it was not told yet |
| `hooks` | `hooks/log.py` | For which texts a change rule has already run |
| `programs` | `programs/runs.py` | Which programs run now. They go on running |

## Losing it, step by step

The project below has two linked notes, and the session follows the instance. One note was edited and not registered when the folder `.flowkit` disappears, as it would in a fresh clone or after `git clean -fdx`.

<!-- setup
flowkit init
mkdir -p robotics/claims
flowkit connect core robotics --name robotics --description "Wiki about robots"
echo "# Захват" > robotics/claims/grip.md
echo "# Датчик" > robotics/claims/sensor.md
flowkit register robotics claims/grip.md --about "Why the gripper slips"
flowkit register robotics claims/sensor.md --about "Which sensor sees the slip"
flowkit link robotics grip based_on sensor
flowkit follow robotics
-->
<!-- run -->
```sh
echo "The pad is too smooth." >> robotics/claims/grip.md
rm -r .flowkit
flowkit check robotics
flowkit links robotics grip
flowkit follow
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 1
  changed:
  - path: claims/grip.md
    id: grip
    outside: true
instance: robotics
note: grip
outgoing:
- relation: based_on
  note: sensor
  type: note
  about: Which sensor sees the slip
  path: robotics/claims/sensor.md
incoming: []
bound: []
```

The notes, their ids and the link are all there, since they are in the map. The edit is found too, because the map has the digest of the registered text. It is marked `outside: true`: nobody remembers that this session worked here before. The binding is gone, and the session has to `follow` again.

What cannot be answered any more is what the note said before:

<!-- run: fails -->
```sh
flowkit revert robotics grip
```

<!-- output -->
```
error:
  code: no_shadow
  message: This machine has no copy of the registered text of claims/grip.md. Look in git, or accept the current text.
  details:
    path: claims/grip.md
```

If the project is in git, `git diff` still shows the difference. Otherwise the owner decides about the text as it is now, with `accept`.

This is why deleting `.flowkit/` is a last resort and not a cleaning. It helps when the database itself is damaged (`store_error`) or was written by a newer FlowKit (`incompatible_store`). For search alone `flowkit index rebuild` is enough. The symptoms and the smaller steps are in [How do I find out what is broken and repair it?](../scenarios/repair-project.md)

## How a write stays whole

**One file.** A file is never changed in place. The new text goes into a temporary file `.flowkit-write-<hex>` in the same folder, is flushed to the disk and takes the place of the old one by renaming. A reader sees the old text or the new one. If the computer stops in between, a temporary file may stay behind; it is no note and may be deleted.

**Several files.** Where one action has to change several files, for example an upgrade that converts state, `replace_files` in `io/content.py` keeps the earlier contents and puts them back if one of the writes fails. This protects against an error and not against a power cut.

**Several processes.** Whoever changes files of the project holds the project lock, an exclusive `flock` on `.flowkit/lock`. It works between processes and disappears with the process that held it, so there is no lock to remove by hand after a crash. It is not reentrant: commands take it, and the functions they call expect it. Things that last long have a lock of their own in `tasks/`, taken before the project lock and never after it, so that two commands cannot wait for each other.

**The database.** Every access is one transaction. A process waits up to 15 s for another one and then answers `store_busy`; repeating the same request is safe.

Editors and git do not take the project lock. If a person saves a note while FlowKit registers it, the digest in the map belongs to one of the two texts, and the next `check` shows the other as an edit.

## The order of writes

Where files and memory are both written, the original comes first. If the process dies in between, what is missing is something that can be noticed or made again.

| Action | Order | If it stops half-way |
|---|---|---|
| Register a note | map, then copy in `shadow/`, then observers | The note is registered. `revert` may lack its text, notices of this edition may be missing |
| Register a note that came from another instance | everything is checked, then the handover is written with the map it leaves last, then the registration | The note is in the new instance with the edition it had, or for a moment in both maps, which `check` names under `claimed_twice`. Register it there without `--moved-from`; see [What does registering a note do, and what does it refuse?](../contracts/registration.md) |
| Close a work | archive, then the live file | The work is in both and never in neither. Closing it again finishes the job |
| Save what an operation changed | state files, then the receipt | A repeated request runs the operation again |
| Answer with texts told once | answer, then confirmation | The texts come again |

## What this means for a new feature

Ask what happens to it in a fresh clone. If the answer has to be "it is still there", it belongs into a file of the project with a form that git can merge, and into the area that owns this file. If the answer may be "it begins anew", it belongs into a table of its own in the database. A value that can be computed from the originals belongs into neither, or into a cache with the digest of what it was computed from, as `maps.json` does it. What a process may keep in memory between two commands is a further step and has rules of its own: [What does a process keep between two commands?](long-lived-processes.md)

The close case that is easy to get wrong is the state of a work. "Who works on it right now" looks like a field of the work and is not one. It is true only on this machine and only for a while, so it is in the database (`presence`), while the status, which everybody has to see after a `git pull`, is in `works.yaml`.
