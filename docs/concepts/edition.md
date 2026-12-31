# What is an edition, and when does a link name one?

An edition is the number of a registered version of a note. The first registration gives 1, and every registration of a changed text adds one. A link names an edition only when what it says rests on that very text, such as a calculation or a decision. Every other link names the note alone and follows its current edition.

## What makes a new edition

Only the registration of another text, whether by `register` or by `accept`. Editing the file without registering it does not, and several edits between two registrations make one new edition. Renaming or moving the file, changing its `about` or type and adding a link do not. `revert` puts the registered text back and leaves the number as it is. With a plugin the edits an agent makes with its editing tools, in folders where notes are kept, are registered by themselves, so the number grows without a command.

## A link to the current text, a link to an edition

A decision relies on a measurement. Written as `замер`, the link means "the measurement, as it is now". Written as `замер@1`, it means "the measurement as it was when this decision was made", and FlowKit keeps that text.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
printf '# Замер\n\nОбмен занимает 3 мс.\n' > robotics/замер.md
printf '# Решение\n\nБерём DDS, см. [замер](замер.md).\n' > robotics/решение.md
flowkit register robotics замер.md решение.md
flowkit link robotics решение based_on замер@1
printf '# Замер\n\nОбмен занимает 7 мс.\n' > robotics/замер.md
flowkit register robotics замер.md
flowkit read robotics замер@1
```

<!-- output -->
```
...
ref: замер@1
...
edition: 1
current_edition: 2
archived: true
file: /home/you/wiki/robotics/archive/editions/замер/1.md
```

The note is at edition 2, and the decision still leads to the text with 3 ms. `file` is where that text lies: `archive/editions/<id>/<N>` with the extension of the note, in the archive of the instance that owns the note, in git with everything else.

Only the current edition can be pinned for the first time. An older one can be linked to as long as it is still kept because of another reference. One that nobody pinned in time was not kept:

<!-- run -->
```sh
printf '# Замер\n\nОбмен занимает 5 мс.\n' > robotics/замер.md
flowkit register robotics замер.md
```

<!-- run: fails -->
```sh
flowkit read robotics замер@2
```

<!-- output -->
```
error:
  code: edition_unavailable
  message: The text of замер@2 is not kept. Only the current edition of a note can be pinned.
...
```

A kept edition lives as long as something refers to it. When the last such reference goes, FlowKit deletes the copy:

<!-- run -->
```sh
flowkit unlink robotics решение based_on замер@1
```

<!-- output -->
```
...
removed:
- замер@1
links: {}
deleted_editions:
- замер@1
```

References come from links and from closed works: a live work names its materials without an edition, and closing it records the editions they had then. The rules are in [editions](../contracts/editions.md).

## An edition is not a git commit

git records what the files held at each commit. An edition counts registrations. A commit changes no edition, and a new edition commits nothing. FlowKit keeps the text of an older edition only while something is pinned to it; for any other past text, look in git.

Besides the pinned copies, FlowKit keeps on this machine a copy of the current registered text of each note, under `.flowkit/`. It is what a difference is computed from and what `revert` restores. It is not an archive: registering again replaces it.

A number that something is pinned to is not given to another text. A note that takes the id of a removed one whose editions are still pinned continues after the highest of them. When nothing is pinned, the same id begins at 1 again.
