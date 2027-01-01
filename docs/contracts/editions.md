# When is the text of an old edition kept?

FlowKit keeps the text of an edition for as long as something names this edition: a link `id@N` in any map of the project, or the materials of a closed work. The copy is made at the moment when the edition is named, and only the current edition can be named for the first time. When the last such reference is removed, the copy is deleted. An edition that nobody named leaves nothing but its number; its text is the business of git.

What an edition is and when to name one is in [What is an edition](../concepts/edition.md).

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
echo "DDS: задержка 2 мс." > robotics/dds.md
echo "На обмен отводим 4 мс." > robotics/arm/бюджет.md
flowkit register robotics dds.md
flowkit register robotics.arm бюджет.md
flowkit link robotics.arm бюджет based_on robotics:dds@1
```

<!-- output -->
```
added:
- robotics:dds@1
links:
  based_on:
  - robotics:dds@1
archived_editions:
- robotics:dds@1
```

The copy lies in the archive of the instance that owns the note, not of the one that names it: `robotics/archive/editions/dds/1.md`. The path is `<archive>/editions/<id>/<N><ending of the file>`, and the archive is the folder `archive` unless `places` in `instance.yaml` names another one. The copy has the exact bytes of the file. It is an ordinary file of the project: commit it, so that the text is there on other machines too.

## Which edition can be named

| Reference in `link` or `read` | Condition | Result |
|---|---|---|
| `dds@N`, N is kept in the archive | Nothing more | Accepted; the copy is used |
| `dds@N`, N is the current edition | Its text is available: the file has the registered text, or this machine has its copy in `.flowkit/shadow` | Accepted; `link` copies the text to the archive |
| `dds@N` in every other case | An older edition nobody has named, a number that was never reached, or a current text that is not available | `edition_unavailable`; `current` tells the current number |

The second row also holds while the file has an edit that is not registered. The pin then gets the registered text, not what is in the file now. It fails if the machine has no copy of the registered text, as after a fresh clone in which the file was edited before the first check. Register the present text and pin that edition.

**A file over 16 MiB can never be named with an edition**, not even unchanged, because FlowKit keeps no copies of such files. `link` and `read` give `edition_unavailable`, although the number is the current one; refer to such a note without an edition. A work that has such a note among its materials cannot be closed for the same reason; take the material out with `materials-=<reference>` in the command that closes it.

<!-- run -->
```sh
echo "Измерено: 3 мс." >> robotics/dds.md
flowkit register robotics dds.md
echo "Измерено на стенде: 2.8 мс." >> robotics/dds.md
flowkit register robotics dds.md
flowkit read robotics.arm robotics:dds@1
```

<!-- output -->
```
ref: robotics:dds@1
instance: robotics
path: dds.md
status: unchanged
id: dds
type: note
edition: 1
current_edition: 3
archived: true
file: /home/you/wiki/robotics/archive/editions/dds/1.md
```

Edition 1 can be read, because a link names it. Edition 2 differs in one condition: nobody named it while it was current.

<!-- run: fails -->
```sh
flowkit link robotics.arm бюджет based_on robotics:dds@2
```

<!-- output -->
```
error:
  code: edition_unavailable
  message: The text of robotics:dds@2 is not kept. Only the current edition of a note can be pinned.
  details:
    reference: robotics:dds@2
    current: 3
```

Nothing has changed: no link was added, no file was written. Retrying does not help. Pin the current edition, link without an edition, or look for the old text in the history of git.

## What counts as naming an edition

| Reference | Keeps the text |
|---|---|
| A map link `id@N` or `address:id@N`, from the same or another instance, also from a broken instance whose map can be read | yes |
| `materials` of a closed work. Closing pins each material to its current edition, see [What rules does a work follow](works.md) | yes |
| `materials` of an open work | no, they follow the current edition |
| A map link without an edition | no |
| `@1` written in a text, or a link in a text | no |
| Reading `dds@1` | no |

## When a copy is deleted

`unlink` and `forget` remove links, and `reopen` of a closed work turns its materials back into references without editions. If one of them removes the last reference to an edition, its copy goes in the same step, together with the folder of the note when that becomes empty, and the answer lists it as `deleted_editions`:

<!-- run -->
```sh
flowkit unlink robotics.arm бюджет based_on robotics:dds@1
```

<!-- output -->
```
removed:
- robotics:dds@1
links: {}
deleted_editions:
- robotics:dds@1
```

- Every other reference in the project counts, not only those of the note at hand. While one is left, the copy stays and `deleted_editions` is absent.
- **When in doubt, nothing is deleted.** While the map of any instance, or a file of works that could hold a reference, cannot be read, or an instance is broken, FlowKit does not know what they name. The reference is removed, the copy stays.
- A copy that lost its last reference in another way stays too: after a map was edited or merged by hand, after an instance was disconnected. [`problems`](problems.md) lists such copies as `unpinned_editions` with their files. They harm nothing; delete the file by hand if you want to.

Forgetting the note itself does not delete kept editions of it. As long as something names `dds@1`, the text stays, but no command finds it, because the id leads to no note: `unknown_note`. When a file is registered under the same id again, its editions go on after the highest kept one, so `dds@1` still means the old text and never the new one. For the same reason another note cannot be renamed to an id under which old editions are kept (`id_taken`).

## What moves along

When a note goes to another instance, its kept editions go to the archive of that instance, and the pinned links and materials are rewritten: [What does a note keep when it moves to another instance](notes-changing-instance.md). Correcting an address with `relink` changes the references and leaves the numbers as they are. Renaming or moving the file changes neither; an older copy keeps the ending that the file had when it was made.

## What is not guaranteed

- FlowKit does not watch the copies. Somebody who edits `archive/editions/dds/1.md` changes what `dds@1` says, and no checksum tells. An agent asks the owner before it touches the archive.
- A copy that was deleted by hand is not restored. The reference then fails with `edition_unavailable` and `problems` reports it, as a dangling link or as a dead material.
- A new edition does not move a pin. The notes that rely on the note are told, see [Who is told when a note changes](dependents.md), and somebody decides whether to pin the new text.

The guarantee is broken if a reference `id@N` that was accepted cannot be read later although nobody touched the archive, or if a copy that something names is deleted.
