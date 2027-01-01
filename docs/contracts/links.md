# What does FlowKit guarantee about links between notes?

`flowkit link <instance> <note> <relation> <target>...` writes a link into the map only if the relation is known to one of the two sides, joins notes of these types, and every target exists and may be used from the instance. All targets of a call are written or none. The link names the target by its permanent id, so it survives renaming and moving the file. `flowkit links` shows a note's links in both directions across the project. Links in the *text* of a note are compared with the map and reported; they never block anything, and FlowKit never turns one into a map link.

Why there are two kinds of links is in [Why is a link between notes both in the text and in the map](../concepts/link.md).

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
echo "DDS передаёт сообщения без брокера." > robotics/dds.md
echo "На обмен отводим 4 мс, см. [обзор](../dds.md)." > robotics/arm/бюджет.md
flowkit register robotics dds.md --about "Обзор DDS"
flowkit register robotics.arm бюджет.md
flowkit link robotics.arm бюджет based_on robotics:dds
```

<!-- output -->
```
note: бюджет
path: бюджет.md
added:
- robotics:dds
links:
  based_on:
  - robotics:dds
```

## What a link is made of

The **source** is a note of the instance named first, given by path or id. You can add and remove links only of notes of the instance you name; to link the other way, name the other instance. The **target** is a reference `[address:]id[@edition]`; how one is written is in [How are instances and notes named](addresses.md). A target in the same instance is stored without an address, however you wrote it: `robotics.arm:x` inside `robotics.arm` becomes `x`.

A target without an edition follows the note as it changes. With `@N` the link is *pinned* to one text, which is then kept: [When is the text of an old edition kept](editions.md). A link to a note and a pinned link to the same note are two links, and both may stand side by side.

The result has `note`, `path`, `links` with all links of the source, `added` with the references that are new, and `archived_editions` when a text was copied for a pin. Adding a link that is there already gives `added: []` and is no error, so a call may be repeated.

## Which relations fit

A relation may be defined by Core, by the extension of the source's instance or by that of the target's. An instance cannot define its own. [`types`](looking-up-notes.md) lists those of Core and of one instance.

A definition may limit the types of the notes on each side with `from` and `to`; the relations of Core join any two notes. The check looks at the type of each note at this moment. If both extensions define a relation of the same name, one definition that fits is enough.

<!-- setup
flowkit approve --path ~/flowkit/examples/extensions/reading-list
-->

The example extension `reading-list` has the relation `summarises`, from a `summary` to a `source`:

<!-- run: fails -->
```sh
flowkit connect ../flowkit/examples/extensions/reading-list reading
mkdir reading/sources reading/summaries
echo "Спецификация DDS 1.4" > reading/sources/spec.md
echo "Главное из спецификации" > reading/summaries/spec.md
flowkit register reading sources/spec.md --type source --id spec
flowkit register reading summaries/spec.md --type summary --id конспект
flowkit link reading конспект summarises spec
flowkit link reading spec summarises конспект
```

<!-- output -->
```
error:
  code: relation_mismatch
  message: The relation summarises does not join reading-list.source to reading-list.summary.
  details:
    relation: summarises
    types:
      from: reading-list.source
      to: reading-list.summary
    allowed:
    - from:
      - reading-list.summary
      to:
      - reading-list.source
```

The first `link` was accepted, the second has the same two notes in the other direction. The constraint is checked only when a link is added. If the type of a note changes later, its links stay as they are, and `problems` lists those that no longer fit as `unfit_links`.

## What `link` refuses

| Error | Condition | What to do |
|---|---|---|
| `not_registered` | The source is not in the map of the instance | `register` it |
| `invalid_note_reference` | The target is not of the form `[address:]id[@edition]`, for example a path | Use the id |
| `unknown_instance`, `broken_instance` | The address names no connected instance, or a disabled one | Correct it, or repair the instance |
| `not_visible` | The instance has excluded the extension of the target's instance | Change `extensions` in `instance.yaml`, see [Which other extensions and notes can an instance use](visibility.md) |
| `unknown_note` | The target's instance has no note with this id | Look it up with `map` or `search` |
| `edition_unavailable` | The text of the named edition is not kept | Pin the current edition, or link without one |
| `invalid_request` | The note would link to itself | Name another note |
| `unknown_relation` | Neither Core nor one of the two extensions defines it; `known` lists the names | Choose one of these |
| `relation_mismatch` | The types do not fit; `allowed` says which would | Choose another relation, or correct a type with `describe` |

After a refusal the map and the archive are as before, also when only one of several targets was wrong:

<!-- run: fails -->
```sh
flowkit link robotics.arm бюджет about robotics:dds robotics:mqtt
```

<!-- output -->
```
error:
  code: unknown_note
  message: robotics has no note with the id 'mqtt'.
  details:
    reference: robotics:mqtt
    address: robotics
```

There are no links to notes of another project: a reference has no way to name one. Links to web pages belong into the text.

## Remove a link

`flowkit unlink <instance> <note> <relation> <target>...` removes exactly the links named, all or none. The target need not exist any more, so a link that leads nowhere can always be removed. The reference must be the one that is stored, with the edition if it has one: `robotics:dds` does not remove `robotics:dds@1`. A link that is not there is `unknown_link`, and `details.links` shows those that are. The result has `removed` and, when a pin was the last one, `deleted_editions`.

`link` and `unlink` change only the map. No edition grows, and nobody is told: a link says something about the source's reasoning, not about its text.

## See the links of a note

<!-- run -->
```sh
flowkit links robotics dds
flowkit links robotics.arm robotics:dds
```

<!-- output -->
```
instance: robotics
note: dds
outgoing: []
incoming:
- relation: based_on
  note: robotics.arm:бюджет
  type: note
  path: robotics/arm/бюджет.md
instance: robotics.arm
note: robotics:dds
outgoing: []
incoming:
- relation: based_on
  note: бюджет
  type: note
  path: robotics/arm/бюджет.md
```

Both calls ask about the same note, from two instances; references in an answer are written as they look from the instance that asks. `outgoing` comes from the note's own entry. `incoming` is collected from all maps of the project, also those of broken instances. A map that cannot be read is named in `not_checked`, with the reason: links from there are missing in the answer.

| Field of a link | Value |
|---|---|
| `relation` | Its name |
| `note` | The other note. An outgoing pinned link shows its `@N` here |
| `pinned` | Only for incoming links: the edition that the other note has pinned |
| `type`, `about`, `path` | Those of the other note; the path is relative to the project |
| `problem` | Instead of these three, when the other note cannot be reached: `unknown_note`, `unknown_instance`, `broken_instance`, `not_visible` or `edition_unavailable` |

A note in an instance that is not visible is named, but nothing of its description is given. Each direction shows at most 100 links; `--limit`, `--offset` and `counts` work as in [every answer that lists something](command-answers.md). Links always tell the present: they are read from the maps in each call, and `.flowkit/maps.json` only saves parsing maps that did not change.

A map that git merged or a person edited may hold any well-formed reference. Such a link is shown with its `problem` and listed by [`problems`](problems.md) under `dangling_links`; it does not break the map.

## Links in the text

Reports about links in texts come with `register`, `accept` and moves found by `check`, and from `problems` for all notes of an instance. They read files ending in `.md` or `.markdown` that are UTF-8 and at most 16 MiB. In other files FlowKit looks for no links.

| Written | Read as |
|---|---|
| `[text](path.md)`, `[text](<path with spaces.md>)`, `[text](my%20note.md)`, `![picture](p.png)` | A path relative to the folder of the note. A part after `#` and a title are ignored |
| `[[name]]`, `[[name\|text]]`, `[[name#part]]`, `[[folder/name]]` | A name: the file name with or without its ending, or the id |
| Addresses with a scheme such as `https:`, paths that begin with `/`, links to a heading only | No links between notes |
| Anything in fenced code blocks and in `code spans` | No links |
| `[text][label]` with the address in another line | Not recognized |

**How a name finds its note.** Letter case does not matter. Notes of the same instance come first; only if none fits, those of the whole project. Several notes that fit equally make the link `ambiguous`; write a folder before the name, or use the id, which wins among files of the same name.

<!-- run -->
```sh
mkdir -p robotics/обзоры robotics/черновики
echo "Брокер" > robotics/обзоры/mqtt.md
echo "Черновик" > robotics/черновики/mqtt.md
echo "x = 1" > robotics/stand.py
flowkit register robotics обзоры/mqtt.md
flowkit register robotics черновики/mqtt.md --id заготовка
echo "[[DDS]], [[mqtt]], [[черновики/mqtt]], [код](stand.py), [нет](old.md), [[нигде]]" > robotics/сравнение.md
flowkit register robotics сравнение.md
```

<!-- output -->
```
  id: сравнение
  type: note
  edition: 1
  unlinked_prose:
  - target: dds
    link: '[[DDS]]'
    line: 1
  - target: mqtt
    link: '[[mqtt]]'
    line: 1
  - target: заготовка
    link: '[[черновики/mqtt]]'
    line: 1
  broken_prose:
  - link: old.md
    line: 1
    reason: missing
  - link: '[[нигде]]'
    line: 1
    reason: missing
```

| What a text link leads to | Report |
|---|---|
| A note that this note links in the map, with any relation and any edition | None |
| Another registered note | `unlinked_prose`, once for each target, with the reference to use in `link` |
| A file or folder that exists and is no note, such as `stand.py` | None. A `[[name]]` finds only files inside instances that could be registered; for any other file it is `missing` |
| Nothing | `broken_prose` with `reason: missing` |
| Several notes | `broken_prose` with `reason: ambiguous` |
| A path outside the project | None |
| A note in an instance that is not visible | None, because the link could not be made |

`unlinked_prose` is a question, not an error: does the text rely on the other note, or does it only mention it? If a relation says it, link; if none does, leave it. The report comes again with each registration of the note.

**After a move** FlowKit finds the notes whose text still leads to the old path and names them as `stale_prose` in the result, throughout the project. It does not change them: map links need no correction, and texts are the author's. This report comes once, with the move; afterwards the same links are `broken_prose` of the notes they stand in. A note that went to another instance has no `stale_prose` in the answer, so look at `problems` after that.

## What is not guaranteed

- That the source and the target agree. A link says what somebody claimed. When the target changes, the notes that link to it are told, see [Who is told when a note changes](dependents.md).
- That a link leads somewhere for ever. `forget --force`, `disconnect` and a changed address leave links without a note. They stay in the map and are reported.
- That related notes are linked. `problems` lists notes without any map link as `isolated`, which may be right.

The guarantee is broken if a refused `link` has changed a map or the archive, if a call added only some of its targets, or if renaming a file changed a map link.
