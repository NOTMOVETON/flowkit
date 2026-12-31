# What is a note, and which files are none?

A note is an ordinary file in a folder of an instance that the instance's map records. It is usually Markdown in a folder of your choice, but any kind of file can be one. It has no header: you and agents read and edit it like any other file. What FlowKit knows about it stands in `map.yaml` of the instance, not in the file.

The map keeps for each note:

- `id`, a permanent name, made from the file name when you give none (`Обзор DDS.md` becomes `обзор-dds`), and kept when the file is renamed or moved;
- `type`, `note` unless said otherwise;
- `about`, one line about what the note says;
- links to other notes, each with its meaning (see [link](link.md));
- `edition`, the number of the registered version (see [edition](edition.md)), and a checksum of the file;
- `on_change`, if the file has a [change rule](change-rule.md) of its own.

The fields and their form are in [map.yaml](../contracts/map-yaml.md).

## A file becomes a note when it is registered

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir robotics/обзоры robotics/прошивка
printf '# Обзор DDS\n\nDDS передаёт сообщения без брокера.\n' > "robotics/обзоры/Обзор DDS.md"
printf 'print("ping")\n' > robotics/прошивка/ping.py
flowkit register robotics "обзоры/Обзор DDS.md" --about "Как DDS передаёт сообщения"
flowkit check robotics
```

<!-- output -->
```
...
notes:
- status: new
  path: обзоры/Обзор DDS.md
  id: обзор-dds
  type: note
  about: Как DDS передаёт сообщения
  edition: 1
instances:
- instance: robotics
  unchanged: 1
  other_unregistered: 1
```

The file itself has not changed; its entry is in `robotics/map.yaml`. With a plugin, what an agent writes with its editing tools where notes are kept is registered by itself; otherwise the agent or you run `register`.

## Close cases that are not notes

**Source code next to notes.** `ping.py` lies in the instance folder but in no folder where notes are. `check` only counts it (`other_unregistered`) and does not ask anybody to register it. It is still allowed: `register robotics прошивка/ping.py` makes it a note, and then it is one like any other. The difference is only where the file lies, and with it whether FlowKit proposes it. It proposes a new file that lies in a folder the map describes, next to a registered note, or directly in the folder of an instance other than the project root.

**A file the configuration names.** The file that `instance.yaml` names under `rules`, a replaced text or a type template is given to agents as what it is. It is not a note and cannot become one while it is named there:

<!-- run: fails -->
```sh
printf 'Писать по-русски.\n' > robotics/правила.md
printf 'rules: {file: правила.md}\n' >> robotics/instance.yaml
flowkit register robotics правила.md
```

<!-- output -->
```
error:
  code: ignored_path
  message: 'правила.md is not a note: the configuration of the project or an instance uses it as rules, a replaced text or a template.'
...
```

A file that was a note before the configuration named it stays one.

**An ignored file.** Build output and data are kept out with `flowkit ignore`, and in a git repository what git ignores is left out too. A git rule that covers the whole folder of an instance, or a whole folder that the map describes, does not hide it: FlowKit was told to look after that folder.

<!-- run: fails -->
```sh
flowkit ignore robotics --add "*.log"
echo "12:00 start" > robotics/обзоры/замеры.log
flowkit register robotics обзоры/замеры.log
```

<!-- output -->
```
...
error:
  code: ignored_path
  message: The map ignores обзоры/замеры.log. Use force to register it all the same.
...
```

This one is a choice and can be overridden with `--force`.

**FlowKit's own files** (`instance.yaml`, `map.yaml`, everything in the state and archive folders), files and folders whose names begin with a dot, symbolic links, the files of a [nested instance](nested-instance.md) and everything in `.secrets` are never notes of the instance, and `--force` changes nothing about that. The complete list is in [map.yaml](../contracts/map-yaml.md).

## What follows

- A header that you write into a note is part of its text. FlowKit takes nothing from it: the type, the name and the links come from the map.
- Because the facts are in the map, renaming a file by hand does not lose them. A moved file that was not edited is followed by itself; see [move or delete a note](../scenarios/move-or-delete-note.md).
- A file above 4 MiB can be a note but is not searched. Of a file above 16 MiB FlowKit keeps no copy, so it can show no difference for it and cannot revert it.
- One note answers one question. Core tells agents this rule; FlowKit does not check it.

What registering does and refuses is in [registration](../contracts/registration.md).
