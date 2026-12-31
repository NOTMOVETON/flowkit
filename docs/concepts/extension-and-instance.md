# What is the difference between an extension and an instance?

An extension is a method: how one kind of work is done. An instance is that method applied to one case: a folder of your project that holds what is known and going on there. The extension holds skills, instructions, descriptions of note types and, if needed, code, and nothing about you. The instance holds all the data. One extension can serve many instances, and an instance keeps its data when the method gets a new version.

| | Extension | Instance |
|---|---|---|
| Holds | `extension.yaml`, instructions, contracts, note types and relations, a declaration of the state, a first folder layout, code of operations and programs | `instance.yaml` with local rules and settings, `map.yaml`, notes, `state/`, `archive/` |
| Lies | in the store of one user (`~/.local/share/flowkit/extensions/<id>/<version>/`), or in a folder that is used in [working mode](working-mode.md) | in the project folder, in git |
| Changes when | its author releases another version | somebody works in it |

## Where the line is

Ask of a piece of text or data: would it be just as right in another folder where the same kind of work is done? If so, it belongs to the extension. If it is right only here, it belongs to the instance.

Take the extension `reading-list`, which keeps a queue of things to read. Connect it to two folders and add one item to the queue of the first. Both instances use the same method. The item belongs to one of them.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list reading --description "Что прочитать"
flowkit connect reading-list robotics/reading --description "Статьи о роботах"
```

<!-- run -->
```sh
flowkit set reading queue.dds title="Обзор DDS" status=waiting
flowkit state reading
flowkit state robotics.reading
```

<!-- output -->
```
...
state:
  works: {}
  queue:
    dds:
      title: Обзор DDS
      status: waiting
instance: robotics.reading
state:
  works: {}
  queue: {}
```

The second instance has the same kind of queue, because the extension declares it, and nothing in it, because the records belong to the instance. The same split goes through everything else: the extension says that a queue item has a `title` and a `status`, the instance holds the items; the extension offers the skill `read`, the instance holds the summaries that the skill produced.

A second pair of cases differs only in where a rule is written. A line under `rules` in `robotics/reading/instance.yaml` ("Summaries are in Russian") changes how agents work in that instance and in no other. The same line added to the instructions of the extension, released as a new version and taken over with [`upgrade`](../scenarios/upgrade-extension.md), changes every instance of the extension in the project. Which of an extension's texts an instance may add to or replace is in [local rules](../contracts/local-rules.md).

## Who states what

`instance.yaml` names the extension by its id alone:

<!-- run -->
```sh
cat robotics/reading/instance.yaml
grep -A2 'reading-list:' flowkit.yaml
```

<!-- output -->
```
format: 1
extension: reading-list
description: Статьи о роботах
  reading-list:
    version: 1.0.0
...
```

The version and the source stand once, in `flowkit.yaml`, so all instances of one extension in a project use the same version. Another version installed next to it does not get into the project through a new folder:

<!-- run: fails -->
```sh
cp -r ~/flowkit/examples/extensions/reading-list ~/reading-list-2
sed -i 's/^version: 1.0.0/version: 2.0.0/' ~/reading-list-2/extension.yaml
flowkit install ~/reading-list-2
flowkit connect reading-list@2.0.0 other
```

<!-- output -->
```
...
error:
  code: extension_mismatch
  message: The project already uses reading-list@1.0.0. All instances of an extension share one version.
...
```

The extension also decides whether there is any state at all, and all code that works on the state lies in it. An extension without state is fine: its instances are folders of notes with local rules. An instance of [Core](kernel-wrapper-core.md), the extension that comes with FlowKit, is a folder of notes and works with no particular method.

## What follows from the split

- **You can delete or replace the method without touching the data.** `disconnect` removes the instance from `flowkit.yaml` and leaves its folder. Uninstalling an extension removes files from the store of the user and nothing from any project; the instances that need it are disabled until it is installed again.
- **A new version keeps the data.** `upgrade` runs the migration of the new version, if it has one, for every instance of the extension that can be loaded and switches the version only when all of them succeed. What is guaranteed is in [upgrading extensions](../contracts/upgrading-extensions.md).
- **An instance fails alone.** If its extension is missing on this machine, its files break the format or the extension needs another Core, this instance is disabled with the reason. The other instances go on. See [broken instances](../contracts/broken-instances.md).
- **A method can be used without an instance.** `ext:<extension>.<skill>` opens a skill with no folder, map or state, and you decide what to keep of its result. See [use a method once](../scenarios/use-method-once.md).
