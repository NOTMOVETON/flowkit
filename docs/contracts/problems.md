# What does flowkit problems report?

`flowkit problems <instance>` lists everything in the notes of an instance that needs somebody's decision: references that lead nowhere, files that do not match the map, notes and folders nobody described, kept texts nobody names, and secrets that are missing. `flowkit problems` or `problems --all` does it for the whole project and adds the broken instances. It changes nothing: it registers no edit, follows no move and counts as no check. Kinds without findings are left out, so an entry with only `instance` means that nothing was found.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/черновики robotics/код
echo "DDS передаёт сообщения без брокера." > robotics/dds.md
echo "MQTT работает через брокера." > robotics/mqtt.md
echo "Выбираем между [[dds]] и [Zenoh](zenoh.md)." > robotics/черновики/план.md
flowkit register robotics .
flowkit link robotics план based_on mqtt
flowkit forget robotics mqtt --force
mv robotics/dds.md "robotics/Обзор DDS.md"
echo "Сначала замеры." >> robotics/черновики/план.md
echo "print('stand')" > robotics/код/stand.py
flowkit problems robotics
```

<!-- output -->
```
instances:
- instance: robotics
  other_unregistered: 1
  dangling_links:
  - note: план
    relation: based_on
    target: mqtt
    reason: unknown_note
  broken_prose:
  - note: план
    link: zenoh.md
    line: 1
    reason: missing
  unlinked_prose:
  - note: план
    target: dds
    link: '[[dds]]'
    line: 1
  isolated:
  - dds
  changed:
  - черновики/план.md
  moved:
  - id: dds
    previous_path: dds.md
    path: Обзор DDS.md
  unregistered:
  - mqtt.md
  undescribed_folders:
  - черновики
```

## Kinds of problems

Paths are relative to the instance, ids belong to it. The third column names what settles an entry. Look at the notes before you run it: a command that is named here is no permission to decide for the owner.

| Kind | An entry means | What settles it |
|---|---|---|
| `lost_addresses` | Links, materials or routes of this instance name an address that no instance has: `{address, links, materials, routes, relink}` | The command in `relink` |
| `dangling_links` | A map link leads to no usable note: `{note, relation, target, reason}` | `unlink`, or bring the note back |
| `dead_materials` | A material of a work or closed work leads to no usable note: `{work, material, reason}` | `set <instance> works.<name> materials-=<ref>`; a closed work has to be reopened for that |
| `broken_prose` | A link in a text leads nowhere or to several notes: `{note, link, line, reason}` | Edit the text, then `register` |
| `unlinked_prose` | A link in a text leads to a note that the map does not link: `{note, target, link, line}` | `link` if a relation says it, else nothing |
| `isolated` | A note that no map link leaves or reaches (ids) | `link`, or nothing |
| `changed` | Notes whose file has another text (paths) | `register`, or `accept`/`revert` for an edit from outside; `check` tells which it is |
| `missing` | Notes whose file is gone (paths) | `revert`, or `forget`, after asking the owner |
| `moved` | Notes whose file was found elsewhere: `{id, previous_path, path}` | `check` |
| `unregistered` | Files where notes are kept that are not in the map (paths) | `register`, or `ignore` |
| `other_unregistered` | The number of the other unregistered files, such as source code | Nothing |
| `undescribed_folders` | Folders that directly hold notes or new files and have no description | `describe <instance> <folder> --about ...` |
| `unpinned_editions` | Kept texts of old editions that nothing names: `{edition, file}` | Delete the file, after asking the owner |
| `claimed_twice` | A file that two maps have, or a map although it lies in another instance: `{path, belongs_to, claimed_by, resolve}` | The command in `resolve` |
| `secrets` | A secret that the instance needs and cannot use: `{need, secret, problem, message, command}` | The command, run by a person; see [How long does the permission to use a secret hold](secret-grants.md) |

- `reason` in `dangling_links` and `dead_materials` is the error code that using the reference gives: `unknown_note`, `unknown_instance`, `broken_instance`, `not_visible` or `edition_unavailable`. A link to a note in a broken instance is therefore dangling only until that instance works again; do not remove it.
- In `broken_prose` it is `missing` or `ambiguous`. How links in texts are read is in [What does FlowKit guarantee about links between notes](links.md).
- `isolated` looks at map links only. A note that is linked in texts and by no relation is isolated. That is normal for a note nobody has used yet.
- A folder inside a described folder needs a description of its own when it directly holds notes. The folder of the instance itself never does.
- `unpinned_editions` stays empty while the map of any instance, or a file of works, cannot be read, because what it names is unknown.
- `dead_materials` is missing for **all** instances while the file of works or closed works of any one of them cannot be read, and `lost_addresses` then counts no materials. Repair the file first, then ask again.
- Whether a file is `unregistered` or only counted, and when a file counts as moved, is the same as in [a check](change-detection.md). A note that went to another instance is `missing` here and its file `unregistered` there until a check connects the two.

At most 20 entries of each kind are shown for one instance and 5 for each when all are asked for. If something is left out, `counts` has the full number of every kind; `--limit` and `--offset` give the rest.

## The whole project

`problems` without an instance and `problems --all` are the same call; an instance together with `--all` is `invalid_request`. The answer names only the instances where something was found, and `instances: []` means none. An instance whose map cannot be read has `problem: {code, message}` in place of its lists; the others are reported completely. Asked for alone, the same instance gives the error itself, for example `invalid_map`; one that is switched off gives `broken_instance`.

`broken` lists the instances that are switched off, with the reason, as `status` does: [What happens to a project when one instance is broken](broken-instances.md). Their notes are not looked at.

## A lost address and its command

When an instance gets another address, every reference to the old one dangles. `problems` lists each of them under `dangling_links` or `dead_materials` and also groups them by address, because one command corrects them all: `relink: relink <old> <new>`, to be run with `flowkit` before it.

`relink` is there only when exactly one instance can be meant. An instance is a candidate if its map has a note with an id that one of the lost references names, or if it has the skill of a lost route. It must also have a plausible address: the same last name as the lost one, or, if no candidate has that, the same enclosing address with another last name. The instance that holds the references is never a candidate. With no candidate or several the field is absent; find out yourself where the instance went. What the command does is in [What happens to references when the address of an instance changes](changed-addresses.md).

## A file that two maps have

A file belongs to the innermost connected instance around it. Another map may still name it, for example after git merged a branch in which the folder was no instance yet. FlowKit does not choose between the two entries by itself:

<!-- run -->
```sh
cp robotics/map.yaml ~/before.yaml
flowkit connect core robotics/черновики --name drafts
cp ~/before.yaml robotics/map.yaml
flowkit problems robotics.drafts
```

<!-- output -->
```
  claimed_twice:
  - path: robotics/черновики/план.md
    belongs_to: robotics.drafts
    claimed_by:
    - robotics:план
    - robotics.drafts:план
    resolve:
    - register robotics.drafts план.md --moved-from robotics:план
```

The entry is shown for every instance concerned, by `check` too. `path` is relative to the project. `resolve` has one command for each map that should not have the file. The command joins the two entries: the note keeps the id that the owner of the file gave it, the links of both and the later edition, and every reference to the other name follows. It registers the file as well, so an edit of it gets the next edition.

<!-- run -->
```sh
flowkit register robotics.drafts план.md --moved-from robotics:план
flowkit problems robotics.drafts
```

<!-- output -->
```
instance: robotics.drafts
crossed:
- from: robotics:план
  to: robotics.drafts:план
  path: robotics/черновики/план.md
...
```

If both instances keep an old edition with the same number and different texts, the command fails with `version_conflict`, and nothing is changed. Remove the links that pin this edition in one of them, which deletes its copy, and repeat.

## What is not reported

- Whether the content of a note is right, or still fits what it relies on. For that there are [notices](dependents.md).
- Whose edit a `changed` file has. Only `check` knows that, and `problems` before the first check of a session does not spoil it.
- A damaged file of the state. Nothing in the answer hints at it, and neither does `status`. `open <instance>` says "Not available" with the reason in the section of the works, and `state <instance>` fails with `invalid_state`. A damaged *map* is reported, see above.
- A `parent` or an entry of `after` of a work that leads to no work, or works that wait for each other in a circle. Commands refuse to write that, so it comes only from an edit by hand or a merge. What such a work does is in [What rules does a work follow](works.md).
- A type that no longer exists, for example because a [new version of the extension](upgrading-extensions.md) renamed or dropped it. The note keeps the old name in the map and has no rule and no template from it. Compare `types <instance>` with `map <instance> --type <old name>`, and correct the notes with `describe --type`.
- Links whose types no longer fit their relation.
- Mistakes in local rules and settings. [`rules --check`](local-rules.md) finds them.
- Interrupted git merges of maps and state: the instance is broken then with `unresolved_merge`, see [How does FlowKit merge maps and state of two branches](merging.md).

The report is right for the moment of the call. The guarantee is broken if `problems` changes a map, if it is silent about a link that `read` refuses, or if a command given under `relink` or `resolve` changes references other than those to the name it lists. How to work through a long list is in [How do I find dead links and notes nobody describes](../scenarios/tidy-notes.md).
