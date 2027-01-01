# What does flowkit problems report?

`flowkit problems <instance>` lists everything in the notes and works of an instance that needs somebody's decision: references that lead nowhere, types and relations that nothing defines, files that do not match the map, notes and folders nobody described, kept texts nobody names, and secrets that are missing. `flowkit problems` or `problems --all` does it for the whole project and adds the broken instances. It changes nothing: it registers no edit, follows no move and counts as no check. Kinds without findings are left out, so an entry with only `instance` means that nothing was found.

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
| `unknown_types` | A note has a type that neither Core nor the extension nor the instance defines: `{note, type}` | `describe --type` with one that `types` lists |
| `unfit_links` | `link` would refuse this link now: `{note, relation, target, reason}` | `unlink`, then `link` with a relation that fits; or correct a type with `describe --type` |
| `dead_materials` | A material of a work or closed work leads to no usable note: `{work, material, reason}` | `set <instance> works.<name> materials-=<ref>`; a closed work has to be reopened for that |
| `damaged_state` | A file of the state or of the closed works cannot be read: `{part, code, message}`; the message names the file | Correct the file, or restore it from git |
| `unknown_works` | `parent` or `after` of a living work names a work that does not exist: `{work, parent}` or `{work, after}` | `set <instance> <work> parent=` or `after-=<name>` |
| `work_circles` | Works that wait for each other: `{part, works}`, the first name again at the end | Take one relation out in the same way |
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
- In `unfit_links` it is `unknown_relation` or `relation_mismatch`. Types and relations get lost when a [new version of the extension](upgrading-extensions.md) renames or drops them, when a note [goes to another instance](notes-changing-instance.md), or by an edit of the map; a link also stops fitting when one of its notes gets another type. The note and the link go on working, but such a type gives no rule and no template.
- `unknown_works` and `work_circles` come only from an edit by hand or a git merge, because commands refuse to write them. What such a work does is in [What rules does a work follow](works.md#parent-and-order). A `parent` that is closed is no problem.
- `damaged_state` names records and documents too, also of a part that the instance switched off.
- In `broken_prose` it is `missing` or `ambiguous`. How links in texts are read is in [What does FlowKit guarantee about links between notes](links.md).
- `isolated` looks at map links only. A note that is linked in texts and by no relation is isolated. That is normal for a note nobody has used yet.
- A folder inside a described folder needs a description of its own when it directly holds notes. The folder of the instance itself never does.
- `unpinned_editions` stays empty while there is anything in `not_checked`, because what it names is unknown.
- Whether a file is `unregistered` or only counted, and when a file counts as moved, is the same as in [a check](change-detection.md). A note that went to another instance is `missing` here and its file `unregistered` there until a check connects the two.

At most 20 entries of each kind are shown for one instance and 5 for each when all are asked for. If something is left out, `counts` has the full number of every kind; `--limit` and `--offset` give the rest.

## The whole project

`problems` without an instance and `problems --all` are the same call; an instance together with `--all` is `invalid_request`. The answer names only the instances where something was found, and `instances: []` means none. An instance whose map cannot be read has `problem: {code, message}` in place of its lists; the others are reported completely. Asked for alone, the same instance gives the error itself, for example `invalid_map`; one that is switched off gives `broken_instance`.

`broken` lists the instances that are switched off, with the reason, as `status` does: [What happens to a project when one instance is broken](broken-instances.md). Their notes are not looked at.

## What could not be looked at

Beside `instances` the answer has `not_checked` when something in the project that may hold references cannot be read: `[{instance, problem: {code, message}}]`. It names

- a damaged `map.yaml`, and a damaged file of works or closed works, each with the path in `message`. Everything else is reported all the same;
- a broken instance: its map and its closed works count as far as they can be read, its living works and its routes do not.

The links in such a map are missing from the picture, so a note may be listed as `isolated` although a link there leads to it, and a `[[name]]` of a note there is `missing`. Of a damaged file of works `dead_materials` and `lost_addresses` lack the materials. Repair the named places and ask again before you decide that nothing uses a note. Other answers that depend on all references have the same field in the same form: `check`, `register`, `links`, `forget`, `describe --id`, `connect`, `disconnect` and `relink`.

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
- A link in a text that leads out of the project or to a note that is [not visible](visibility.md) from the instance. FlowKit cannot look at the first and could not link the second.
- Mistakes in local rules and settings. [`rules --check`](local-rules.md) finds them.
- Interrupted git merges of maps and state: the instance is broken then with `unresolved_merge`, see [How does FlowKit merge maps and state of two branches](merging.md).

The report is right for the moment of the call. The guarantee is broken if `problems` changes a map, if it is silent about a link that `read` refuses, or if a command given under `relink` or `resolve` changes references other than those to the name it lists. How to work through a long list is in [How do I find dead links and notes nobody describes](../scenarios/tidy-notes.md).
