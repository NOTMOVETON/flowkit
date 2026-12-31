# How do I bring notes I already have into an instance?

Leave the files where they are, connect their folder as an instance, keep what is no note out with `ignore`, and register whole folders: `flowkit register <instance> <folder>`, or `.` for everything that is left. Nothing is moved, renamed or rewritten. Registration only writes into `map.yaml` of the instance.

The starting state: a project `~/wiki` where `robotics` was connected to a folder that already holds files. You ask the agent to get to know it; the answer of `connect` names the skill for that under `initialize` (`robotics.initialize`), which tells the agent to do what follows and to report what it recorded.

```
robotics/
  README.md
  run.log
  build/out.txt
  обзоры/Обзор DDS.md      a link to ../заметки/Замеры.md in the text
  обзоры/Обзор Zenoh.md    a link to a file that does not exist
  заметки/Замеры.md
```

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
mkdir -p robotics/обзоры robotics/заметки robotics/build
printf '# Обзор DDS\n\nDDS без брокера, см. [замеры]''(../заметки/Замеры.md).\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Обзор Zenoh\n\nZenoh, см. [старое]''(Старое.md).\n' > "robotics/обзоры/Обзор Zenoh.md"
printf '# Замеры\n\n3 мс.\n' > robotics/заметки/Замеры.md
printf 'xx\n' > robotics/build/out.txt
printf 'log\n' > robotics/run.log
printf '# Робототехника\n' > robotics/README.md
flowkit connect core robotics --description "Робототехника"
-->

## See what there is

<!-- run -->
```sh
flowkit check robotics
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  other_unregistered: 4
  new:
  - README.md
  - run.log
```

`new` names only the files that look like notes already: those directly in the folder of the instance (unless that folder is the project root), in a described folder or next to a registered note. The four other files are counted as `other_unregistered`. That is not a limit on registration, only on what is suggested.

## Keep out what is no note

<!-- run -->
```sh
flowkit ignore robotics --add "build/**" "*.log"
```

<!-- output -->
```
instance: robotics
ignore:
- build/**
- '*.log'
```

A pattern is relative to the instance folder. `*` stays within one folder, `**` crosses folders, `build/` means the same as `build/**`, and a pattern without `/`, like `*.log`, matches in every folder. Files that git ignores are left out without a pattern, and so are hidden files, symbolic links, the files of FlowKit and nested instances ([the full list](../contracts/map-yaml.md)).

## Register folders

<!-- run -->
```sh
flowkit register robotics обзоры
```

<!-- output -->
```
instance: robotics
notes:
- status: new
  path: обзоры/Обзор DDS.md
  id: обзор-dds
  type: note
  edition: 1
- status: new
  path: обзоры/Обзор Zenoh.md
  id: обзор-zenoh
  type: note
  edition: 1
  broken_prose:
  - link: Старое.md
    line: 3
    reason: missing
```

A folder takes every file below it that nothing ignores. `broken_prose` names a link in a text that leads nowhere. It is reported, the file is not changed. When all files of a folder are of one type, `--type <type>` gives it to the new ones; files already registered keep theirs. `--about`, `--id`, `--moved-from` and `--force` describe single files and are refused for a folder:

<!-- run: fails -->
```sh
flowkit register robotics обзоры --about "Обзоры технологий"
```

<!-- output -->
```
error:
  code: invalid_request
  message: обзоры is a folder; about can only be given for files. Register the folder without that, then use describe for single notes.
...
```

So say what the folders are for with `describe`, then take the rest with `.`, the whole instance:

<!-- run -->
```sh
flowkit describe robotics обзоры --about "Обзоры технологий"
flowkit describe robotics заметки --about "Замеры и наблюдения"
flowkit register robotics .
```

<!-- output -->
```
...
unchanged: 2
notes:
- status: new
  path: README.md
  id: readme
  type: note
  edition: 1
- status: new
  path: заметки/Замеры.md
  id: замеры
  type: note
  edition: 1
```

The goal is reached when `flowkit check robotics` shows no `new` and no `other_unregistered` files, and `flowkit map robotics` lists the notes. Each note still needs a line about what it says, `flowkit describe robotics обзор-dds --about "..."`, because others choose what to read by it, and the links in the texts need their [meaning](write-and-link-notes.md). What is left of that shows [`flowkit problems`](tidy-notes.md). When there are too many notes to describe at once, describe first those that others will look for and say where you stopped.

## A folder with many files

When a registration covers more than 20 files, the answer does not list them all. It counts them by status and names only those that need attention: a link in the text without a relation, a link that leads nowhere, notes that rely on it.

<!-- run -->
```sh
mkdir robotics/статьи
for n in $(seq 1 25); do printf '# Статья %s\n' "$n" > "robotics/статьи/Статья $n.md"; done
printf '# Сводка\n\nСм. [обзор](../обзоры/Обзор%%20DDS.md).\n' > "robotics/статьи/Сводка.md"
flowkit register robotics статьи
```

<!-- output -->
```
instance: robotics
summary:
  new: 26
notes:
- status: new
  path: статьи/Сводка.md
  id: сводка
  type: note
  edition: 1
  unlinked_prose:
  - target: обзор-dds
    link: ../обзоры/Обзор DDS.md
    line: 3
```

## If a file was edited after it was registered

Take the same folder after the import. Somebody, you in an editor or another program, changes a registered note, and a new file appears. A later session, `tomorrow` here, registers the whole instance again:

<!-- run -->
```sh
echo "Проверено на CycloneDDS." >> "robotics/обзоры/Обзор DDS.md"
printf '# Новое\n' > robotics/обзоры/Новое.md
flowkit register robotics . --session tomorrow
```

<!-- output -->
```
instance: robotics
unchanged: 29
changed_outside:
  count: 1
  paths:
  - обзоры/Обзор DDS.md
  message: 'Not registered, because the text was already changed when you came to it. Show the owner the difference and ask: `accept robotics обзор-dds` keeps the text as it is now, `revert robotics обзор-dds` restores the registered text and drops every edit since, or leave it unregistered. If you made the change yourself, for example with a shell command, accept it.'
notes:
- status: new
  path: обзоры/Новое.md
  id: новое
  type: note
  edition: 1
```

The new file is registered. The edited note is not: an edit that the session did not make is yours to [decide](decide-on-outside-edit.md), and a registration of a folder never accepts it for you. The map keeps the edition and the checksum of the registered text until then. Naming that file in the same session is refused too, with `changed_outside` and the difference.

A file that the map or git ignores is refused when you name it, with `ignored_path`; `--force` registers it all the same, and it is then a note like any other. To take a pattern back, use `flowkit ignore robotics --remove "*.log"`. Removing or adding a pattern changes no registered note: a registered file that a new pattern matches stays registered and is named in the answer under `still_registered`.
