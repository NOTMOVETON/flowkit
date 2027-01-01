# Who is told when a note changes that others rely on?

When a note gets a new edition, every instance that has a note linking to it gets a **notice**: which note changed, from which edition to which, and which notes rely on it. The notice is shown to every session that enters that instance until somebody confirms it with `flowkit notices <instance> --ack`. It wakes nobody and blocks nothing; whether the relying notes are still right is for the reader to find out.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
echo "DDS: задержка 2 мс." > robotics/dds.md
echo "На обмен отводим 4 мс." > robotics/arm/бюджет.md
echo "Опрос раз в 5 мс." > robotics/arm/опрос.md
flowkit register robotics dds.md
flowkit register robotics.arm бюджет.md опрос.md
flowkit link robotics.arm бюджет based_on robotics:dds@1
flowkit link robotics.arm опрос requires robotics:dds
echo "Измерено: 3 мс." >> robotics/dds.md
flowkit register robotics dds.md
flowkit notices robotics.arm
```

<!-- output -->
```
notices:
- target: robotics:dds
  from: 1
  to: 2
  notes:
  - note: бюджет
    relation: based_on
    pinned: 1
  - note: опрос
    relation: requires
  text: '`robotics:dds` changed, edition 1 → 2; `бюджет`, `опрос` rely on it'
acknowledged: false
```

| Field | Value |
|---|---|
| `target` | The note that changed, as it is written in the instance asked for |
| `from`, `to` | The edition when the notice began, and the newest one |
| `notes` | The notes of this instance that link to it: `{note, relation}`, with `pinned` when the link names an edition. A note with two links stands here twice |
| `text` | The same as one sentence |

The session that registered the change learns of the dependents at once: `register` and `accept` list them all, across the project, under `dependents`.

## What makes a notice, and what does not

| Event | Notice |
|---|---|
| `register` or `accept` of a changed text, also together with a move | yes |
| An edit of a note with a change rule that `wait`, `changed` or an operation of a rule registered | yes |
| An edit that nobody has registered yet | no; it follows when the edit is registered |
| `revert`, `describe`, a move without an edit, `link`, `unlink`, `forget` | no; the text has no new edition |
| A new note | no; nobody could link to it |
| A map with a higher edition that came with `git pull` or a merge | no; no command of this machine registered it |
| A new edition while the map of the instance that relies on it cannot be read | no, and it does not follow after the repair; its links were unknown at that moment |

A notice goes to the instances whose notes have a **map link** to the changed note, with any relation. The instance of the changed note gets one too if notes there link to it. The direction counts: `бюджет` is based on `dds`, so a change of `dds` concerns `robotics.arm`, and a change of `бюджет` concerns nobody. Three close cases get none:

- A note that links to it only in its text. `register` names such links as `unlinked_prose`; without a relation FlowKit does not know that the text matters.
- A work that has the note among its materials. The session that carries the work hears of it in another way, see [When does a session begin and stop hearing of an instance](bindings.md).
- A note that links to a note which links to the changed one. Notices go one step. If you change `бюджет` because of `dds`, that is a new edition, and those who rely on `бюджет` are told then.

A pinned link gets the notice like any other. The pinned text itself stays readable, see [When is the text of an old edition kept](editions.md); the notice says that there is a newer one.

## Several changes make one notice

There is at most one notice for each changed note in each instance. Further editions raise `to`, and `from` stays, so a reader sees the whole distance that nobody has looked at. `notes` is that of the last change:

<!-- run -->
```sh
echo "После настройки QoS: 1 мс." >> robotics/dds.md
flowkit register robotics dds.md
flowkit notices robotics.arm --ack
flowkit notices robotics.arm
```

<!-- output -->
```
...
  text: '`robotics:dds` changed, edition 1 → 3; `бюджет`, `опрос` rely on it'
acknowledged: true
instance: robotics.arm
notices: []
acknowledged: false
```

`--ack` answers with the notices it removes, all of them whatever `--limit` says, so that none disappears unread. It removes all notices that it lists for everybody, not only for the calling session. There is no way to confirm a single one. The next edition begins a new notice, here with `from: 3`.

Confirm when the relying notes were checked, not when the notice was read: after `--ack` nothing remembers that the question was open. If checking takes longer, make a [work](../concepts/work.md) of it.

## Where notices are shown

| Where | What |
|---|---|
| `open <instance>` | The section "Notices" with the texts of the first 10 and the number of the others |
| `open` | The number for each instance that has some |
| `status` | `counts.notices`, the sum of the project |
| `notices <instance>` | All of them, those whose last change is oldest first; at most 100 at a time, see [What does every command answer](command-answers.md) |

They are kept on this machine in the project database below `.flowkit/`, not in git. Other machines of the same project do not see them, and deleting `.flowkit/` loses them. They do not expire.

Notices are pull, not push: a session that is open and does not ask is not told. What reaches an open session by itself is in [Which events are there, and who is told](events.md).

## A notice follows the names

A notice names notes that may get other names before anybody reads it. It follows them:

- When a note gets another id with `describe --id`, or goes to another instance, the notice has its new name, whether it is the changed note or one that relies on it.
- When a relying note goes to another instance, its part of the notice goes there. If that instance has a notice about the same note already, the two become one with the lower `from` and the higher `to`.
- After an address changed, `relink` corrects the notices together with the links.

<!-- run -->
```sh
echo "Итог: 1 мс, запас есть." >> robotics/dds.md
flowkit register robotics dds.md
mv robotics/arm/опрос.md robotics/опрос.md
flowkit check robotics
flowkit notices robotics
```

<!-- output -->
```
notices:
- target: dds
  from: 3
  to: 4
  notes:
  - note: опрос
    relation: requires
  text: '`dds` changed, edition 3 → 4; `опрос` relies on it'
acknowledged: false
```

Notices are kept by the folder of an instance and go along when the folder is moved and connected at its new place, if FlowKit [recognizes the move](connecting.md#connecting-a-folder-that-was-moved). If it does not, the pending notices of its notes and about them are not shown any more.

It does not follow later decisions. A notice stays when the link that caused it was removed or the changed note was forgotten; confirm it. While the instance of the changed note is not connected, the notice is not shown and not counted, and it is there again when the folder is connected again. `--ack` in the meantime does not remove it, because it only removes what it lists.

## Errors and limits

`notices` fails with `unknown_instance`, `broken_instance` or `project_not_approved`, and changes nothing then. A second `--ack` is no error and gives an empty list.

FlowKit does not judge whether a change matters. A corrected comma makes the same notice as a new result. It neither changes the relying notes nor marks them, and it does not know whether whoever confirmed has checked them.

The guarantee is broken if a registered new edition of a note leaves an instance whose readable map links to it without a notice, or if a notice disappears without `--ack`. An owner's edit from its discovery to the confirmed notice is shown in [What happens when I edit a note myself](../scenarios/decide-on-outside-edit.md); the arguments are in [the reference](../reference/commands/changes.md#notices).
