# How do I move, rename or delete a note?

Move and rename with any tool: a file that moved without other changes is followed by itself, within its instance or into another, and keeps its id, edition and links. A file that was moved and edited is registered with `--moved-from`. A deleted file is reported as missing and you choose: `revert` restores the last registered text, `forget` drops the note from the map.

The participants are the owner, who decides what goes away, and the agent. The starting state: the decision `бюджет-задержки` in `robotics.arm` links to the survey `обзор-dds` in `robotics` with `based_on`, and its text has a link to the survey's file.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
mkdir -p robotics/обзоры robotics/arm/решения
printf '# Обзор DDS\n\nDDS без брокера.\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Бюджет задержки\n\nНа обмен 4 мс, см. [обзор]''(<../../обзоры/Обзор DDS.md>).\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics обзоры
flowkit register robotics.arm решения
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds
-->

## Move or rename

The agent, or you in a file manager, moves the survey and gives it a shorter name. Then the instance is checked, which also happens whenever a session enters it.

<!-- run -->
```sh
mkdir robotics/статьи
mv "robotics/обзоры/Обзор DDS.md" robotics/статьи/DDS.md
flowkit check robotics
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  moved:
  - path: статьи/DDS.md
    id: обзор-dds
    previous_path: обзоры/Обзор DDS.md
    stale_prose:
    - note: robotics.arm:бюджет-задержки
      link: ../../обзоры/Обзор DDS.md
      line: 3
    dependents:
    - note: robotics.arm:бюджет-задержки
      relation: based_on
```

The map now has the new path. The id stays `обзор-dds`, although the file is called otherwise: an id is chosen at the first registration and renaming the file does not change it. `flowkit describe <instance> <note> --id <new>` changes the id, but only while nothing refers to the note; otherwise it is refused with `id_in_use`. Links in maps name ids, so they all still work. Links in the text name paths: `stale_prose` lists those that still lead to the old one. FlowKit does not edit your text; the agent corrects the line in the decision and registers it.

A move into the folder of another instance is followed in the same way. The next check of either instance reports it under `crossed`:

<!-- run -->
```sh
mv robotics/статьи/DDS.md robotics/arm/решения/DDS.md
flowkit check robotics.arm
```

<!-- output -->
```
instances:
- instance: robotics.arm
  unchanged: 2
  crossed:
  - from: robotics:обзор-dds
    to: robotics.arm:обзор-dds
    path: robotics/arm/решения/DDS.md
```

The note is now `robotics.arm:обзор-dds`. Links that named it are rewritten in every map and in works, so the decision now links to plain `обзор-dds`. What else a note keeps and loses when it changes its instance is [in the contract](../contracts/notes-changing-instance.md).

The goal is reached when `check` lists nothing under `missing` or `new` for the moved file and `flowkit links` shows the same links as before.

A file is recognized as moved only when exactly one new file has the text of exactly one missing note. If two files with the same text moved or appeared, FlowKit does not guess; name the old path yourself, as below.

## If the file was also edited

The same start, but the file was moved and changed before anything checked it. The content no longer matches, so to FlowKit one note is missing and one unknown file has appeared:

<!-- run -->
```sh
mv robotics/arm/решения/DDS.md robotics/статьи/DDS.md
echo "Проверено на CycloneDDS." >> robotics/статьи/DDS.md
flowkit check robotics.arm
```

<!-- output -->
```
instances:
- instance: robotics.arm
  unchanged: 1
  missing:
  - path: решения/DDS.md
    id: обзор-dds
```

The agent, which knows that it moved the file, registers it with its former name: a path in the same instance, or `<address>:<id>` from another one.

<!-- run -->
```sh
flowkit register robotics статьи/DDS.md --moved-from robotics.arm:обзор-dds
```

<!-- output -->
```
instance: robotics
crossed:
- from: robotics.arm:обзор-dds
  to: robotics:обзор-dds
  path: robotics/статьи/DDS.md
notes:
- status: changed
  path: статьи/DDS.md
  id: обзор-dds
  type: note
  edition: 2
  dependents:
  - note: robotics.arm:бюджет-задержки
    relation: based_on
```

The note keeps its id and links and gets the next edition. Do not register such a file without `--moved-from`: it would become a new note, and the old one would stay missing with its links. If the edit was somebody else's and you have decided to keep it, the command is `flowkit accept robotics статьи/DDS.md --moved-from <old>` ([outside edits](decide-on-outside-edit.md)).

## Delete

Deleting a file says nothing yet about the note. It is reported as missing, and the agent asks you what you meant.

<!-- run -->
```sh
rm robotics/статьи/DDS.md
flowkit check robotics
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  missing:
  - path: статьи/DDS.md
    id: обзор-dds
```

If it was a mistake, `revert` writes the registered text back from the copy FlowKit keeps on this machine:

<!-- run -->
```sh
flowkit revert robotics обзор-dds
cat robotics/статьи/DDS.md
```

<!-- output -->
```
instance: robotics
notes:
- path: статьи/DDS.md
  status: reverted
# Обзор DDS

DDS без брокера.
Проверено на CycloneDDS.
```

Without that copy, for example in a fresh clone, `revert` refuses with `no_shadow` and git has the text.

If you meant it, the agent drops the note from the map with `forget`. It refuses while something refers to the note:

<!-- run: fails -->
```sh
flowkit forget robotics обзор-dds
```

<!-- output -->
```
error:
  code: note_in_use
  message: обзор-dds is used by robotics.arm:бюджет-задержки (based_on). Remove these references first, with unlink or set <part>.<work> materials-=обзор-dds, or use force to leave them without a note.
...
```

Nothing changed. Remove the references, then forget:

<!-- run -->
```sh
flowkit unlink robotics.arm бюджет-задержки based_on robotics:обзор-dds
rm robotics/статьи/DDS.md
flowkit forget robotics обзор-dds
```

<!-- output -->
```
...
instance: robotics
path: статьи/DDS.md
id: обзор-dds
forgotten: true
file_exists: false
```

The note is gone from the map, together with its copy and the editions that nothing else pins. `forget` never deletes the file: on a note whose file is there it answers `file_exists: true`, and the file is an unregistered file again. `--force` forgets a note that is still referred to; those references then lead nowhere, and [`problems`](tidy-notes.md) lists them. Deleting a note or anything in the archive is something the agent asks you about.
