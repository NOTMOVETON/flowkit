# How do I write two notes and link them?

Write two ordinary Markdown files, give each folder a line that says what belongs there, `register` both files, and record with `link` what the one means to the other. The link in the text is for the reader of the text; the link in the map carries the meaning, and FlowKit never guesses it.

Here the agent records a survey of DDS in `robotics` and a decision about a latency budget in `robotics.arm` that rests on it. The starting state: a project `~/wiki` with two instances of Core, `robotics` and, inside its folder, `robotics.arm`. In a conversation you ask for the result ("запиши решение: на обмен 4 мс, на основании обзора") and the agent does the steps below.

## Write the files

A note has no header and no special name: it is a file in a folder of its instance. What FlowKit knows about it stays in `map.yaml` of the instance ([what a note is](../concepts/note.md)).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
-->

<!-- file: robotics/обзоры/Обзор DDS.md -->
```markdown
# Обзор DDS

DDS передаёт сообщения без брокера. Задержка зависит от настроек QoS.
```

<!-- file: robotics/arm/решения/Бюджет задержки.md -->
```markdown
# Бюджет задержки

На обмен сообщениями отводим 4 мс, см. [обзор](<../../обзоры/Обзор DDS.md>).
```

The second file links to the first with an ordinary relative link. The angle brackets let the path contain spaces.

## Describe the folders and register

A description of a folder tells the next agent what to put there. `register` enters a file into the map: it gets an id, a type, the edition 1 and a checksum.

<!-- run -->
```sh
flowkit describe robotics обзоры --about "Обзоры технологий"
flowkit describe robotics.arm решения --about "Принятые решения и их причины"
flowkit register robotics "обзоры/Обзор DDS.md" --about "От чего зависит задержка в DDS"
flowkit register robotics.arm "решения/Бюджет задержки.md" --about "Сколько времени отводим на обмен"
```

<!-- output -->
```
...
  path: решения/Бюджет задержки.md
  id: бюджет-задержки
  type: note
  about: Сколько времени отводим на обмен
  edition: 1
  unlinked_prose:
  - target: robotics:обзор-dds
    link: ../../обзоры/Обзор DDS.md
    line: 3
```

The id comes from the file name; `--id` chooses another. Inside its instance a note is named `бюджет-задержки`, from another instance of the project `robotics.arm:бюджет-задержки` ([addresses](../contracts/addresses.md)). `unlinked_prose` names a link in the text that the map does not have yet. It is a finding, not an error: the registration is done. In the same way `broken_prose` names a link or a `[[name]]` in the text that leads to no file, or that several notes could mean. Registering a note again without changes answers `status: unchanged` with the same findings, so it is also the way to ask what one file still lacks; `flowkit problems robotics.arm` [asks for the whole instance](tidy-notes.md).

With a plugin the agent's edits through its editing tools are registered by themselves, and the agent is told the same findings. This happens for files that are notes already and for new files directly in the folder of an instance (not in the project root), next to registered notes, or in a described folder. A file written with a shell command, and the first note of a new, undescribed folder, the agent registers itself. All conditions of registration are [in its contract](../contracts/registration.md).

## Choose the relation and link

`flowkit types` lists the relations an instance may use, each with its meaning and direction.

<!-- run -->
```sh
flowkit types robotics.arm
```

<!-- output -->
```
instance: robotics.arm
types:
- name: note
  defined_by: core
...
relations:
- name: based_on
  defined_by: core
  description: The source uses the target as evidence, as a decision or as earlier content. From the conclusion to its ground.
- name: part_of
  defined_by: core
  description: The source is a component of the whole that the target describes. From the part to the whole.
...
```

The decision rests on the survey, so the relation is `based_on`, and it goes from the decision to the survey. A link is written on the note of your instance; the target may lie in any instance [visible](../contracts/visibility.md) from it.

<!-- run -->
```sh
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds@1
```

<!-- output -->
```
instance: robotics.arm
note: бюджет-задержки
path: решения/Бюджет задержки.md
added:
- robotics:обзор-dds@1
links:
  based_on:
  - robotics:обзор-dds@1
archived_editions:
- robotics:обзор-dds@1
```

`@1` pins the link to the edition the decision relied on. FlowKit then keeps the text of that edition for as long as something names it, which is what `archived_editions` says. Every registered change of a note raises its edition, and a link without `@1` follows the current one; pin only where the conclusion depends on exactly that text ([editions](../concepts/edition.md)). History beyond the pinned texts is the business of git.

## See that both directions are there

<!-- run -->
```sh
flowkit links robotics обзор-dds
```

<!-- output -->
```
instance: robotics
note: обзор-dds
outgoing: []
incoming:
- relation: based_on
  note: robotics.arm:бюджет-задержки
  type: note
  about: Сколько времени отводим на обмен
  path: robotics/arm/решения/Бюджет задержки.md
  pinned: 1
```

The goal is reached: the survey shows that the decision relies on it, registering the decision again no longer reports `unlinked_prose`, and when the survey changes, `robotics.arm` will [get a notice](decide-on-outside-edit.md). `flowkit map robotics.arm` lists the notes and folders of an instance, `flowkit read robotics.arm robotics:обзор-dds` gives the file of a note and tells whether it changed since registration ([what these return](../contracts/looking-up-notes.md)).

## If the link is refused

The files stay registered and the map stays as it was; correct the command and repeat it.

A relation that no extension of the instance defines:

<!-- run: fails -->
```sh
flowkit link robotics.arm бюджет-задержки depends_on robotics:обзор-dds
```

<!-- output -->
```
error:
  code: unknown_relation
  message: No relation 'depends_on' between robotics.arm and robotics.
  details:
    relation: depends_on
    known:
    - about
    - based_on
...
```

A target that is not a registered note. Register the file first, or check the id with `flowkit map`:

<!-- run: fails -->
```sh
flowkit link robotics.arm бюджет-задержки about robotics:обзор-qos
```

<!-- output -->
```
error:
  code: unknown_note
  message: robotics has no note with the id 'обзор-qos'.
...
```

Also refused are a link of a note to itself (`invalid_request`), a relation whose types do not fit, such as a relation from summaries to sources on two plain notes (`relation_mismatch`), and an edition that is not kept (`edition_unavailable`). Several targets in one command are added all or none. The complete rules are [in the contract of links](../contracts/links.md).

## Change your mind

`unlink` takes the same arguments as `link` and removes exactly the link as it is written, with its edition. The edition that nothing names any more is deleted.

<!-- run -->
```sh
flowkit unlink robotics.arm бюджет-задержки based_on robotics:обзор-dds@1
```

<!-- output -->
```
instance: robotics.arm
note: бюджет-задержки
path: решения/Бюджет задержки.md
removed:
- robotics:обзор-dds@1
links: {}
deleted_editions:
- robotics:обзор-dds@1
```

Without `@1` the command would be refused with `unknown_link`, and the error lists the links the note has. The link in the prose is yours; `unlink` does not touch the file.
