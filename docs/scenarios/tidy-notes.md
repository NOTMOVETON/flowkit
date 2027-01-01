# How do I find dead links, unregistered files and folders nobody describes?

Run `flowkit problems --all`, or `flowkit problems <instance>` for one. It compares the maps, the files and the texts and lists what leads nowhere, what nothing leads to, and what is there but not registered or described. It changes nothing: you or the agent fix each item with the command that fits it.

The participant is an agent that you asked to put a part of the wiki in order, or you in a terminal. The starting state: `robotics` has notes that were written and moved around for a while.

```
robotics/
  обзоры/Обзор DDS.md     its text links to Старое.md, which does not exist
  обзоры/Новое.md         written with a shell command, never registered
  черновики/Набросок.md   registered, linked to nothing, its folder has no description
  build/out.txt           not a note
```

A work of `robotics` also names a note that was forgotten with `--force`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/обзоры robotics/черновики robotics/build
printf '# Обзор DDS\n\nDDS, см. [старое]''(Старое.md).\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Обзор Zenoh\n' > "robotics/обзоры/Обзор Zenoh.md"
flowkit describe robotics обзоры --about "Обзоры технологий"
flowkit register robotics обзоры
printf '# Набросок\n' > robotics/черновики/Набросок.md
flowkit register robotics черновики
printf '# Новое\n' > robotics/обзоры/Новое.md
printf 'x\n' > robotics/build/out.txt
flowkit set robotics works.dds title="Сравнить DDS и Zenoh" materials+=обзор-zenoh
rm "robotics/обзоры/Обзор Zenoh.md"
flowkit forget robotics обзор-zenoh --force
-->

## Look

<!-- run -->
```sh
flowkit problems --all
```

<!-- output -->
```
instances:
- instance: robotics
  other_unregistered: 1
  dead_materials:
  - work: 'work robotics: dds'
    material: обзор-zenoh
    reason: unknown_note
  broken_prose:
  - note: обзор-dds
    link: Старое.md
    line: 3
    reason: missing
  isolated:
  - обзор-dds
  - набросок
  unregistered:
  - обзоры/Новое.md
  undescribed_folders:
  - черновики
```

An instance without problems is not listed. Broken instances are listed apart, under `broken`, with the reason ([repairing a project](repair-project.md)). Of each kind the answer gives at most 20 entries for one instance and 5 when all are looked at, and `counts` says how many there are; `--limit` and `--offset` give the rest.

## Fix, one kind at a time

- `broken_prose`: a link in a text leads to no file, or a `[[name]]` fits several notes. Fix the line in the file and register it.
- `dead_materials` and `dangling_links`: a work or a link of a map names a note or an edition that is not there. Drop the reference, with `set <instance> works.<work> materials-=<ref>` or `unlink`, or bring the note back.
- `unknown_types` and `unfit_links`: a note has a type, or a link a relation, that the extension no longer defines or that does not fit. Give the note another type with `describe --type`, or `unlink` and link anew.
- `unlinked_prose`: a link in a text leads to a note, but the map does not say what the link means. Add the relation with [`link`](write-and-link-notes.md) if one fits; otherwise it may stay.
- `changed` and `missing`: a registered note has another text now, or its file is gone. If the agent did not do it itself, it asks you ([an edit](decide-on-outside-edit.md), [a missing file](move-or-delete-note.md)).
- `unregistered`: a file that looks like a note is not in the map. Register it, or keep it out with `ignore`. `other_unregistered` counts files that are only somewhere in the folder, such as build output.
- `isolated`: no link of any map leaves or reaches the note. That is not wrong in itself; link it where it belongs, so that others find it by following links.
- `undescribed_folders`: a folder holds notes and has no line that says what belongs there. Add one with `describe`.

The same command also finds what concerns more than notes: an extension's need for a secret that is not met (`secrets`), references that still use an old address of an instance (`lost_addresses`) and files that two maps claim (`claimed_twice`). All kinds and what settles each are [in the contract of problems](../contracts/problems.md).

`problems` and `check` differ in one thing that matters here: `check` follows moved files and writes the map, `problems` writes nothing and lists a moved file under `moved`. If the map of one instance cannot be read, `--all` says so for that instance under `problem` and goes on with the others. `not_checked` beside the list names every damaged file and broken instance whose references are unknown: until they are repaired, a note that looks unused may be used there.

<!-- run -->
```sh
flowkit ignore robotics --add "build/**"
flowkit register robotics обзоры/Новое.md
flowkit describe robotics черновики --about "Черновики"
printf '# Старое\n' > robotics/обзоры/Старое.md
flowkit register robotics обзоры/Старое.md
flowkit link robotics обзор-dds based_on старое
flowkit set robotics works.dds materials-=обзор-zenoh
flowkit problems robotics
```

<!-- output -->
```
...
instances:
- instance: robotics
  isolated:
  - новое
  - набросок
```

The goal is reached when what is left is what you accept: here two notes that nothing is linked with yet. For an instance without any finding the answer is `instances:` with an entry that has only its name.

One thing this command does not list: a note without a line about its content. `flowkit map robotics` shows every note with its `about`; add a missing one with `flowkit describe robotics <note> --about "..."`.

## If a link still names a note that was dropped

The same wiki, but the note that others link to is forgotten with `--force`, which leaves the references in place.

<!-- run -->
```sh
rm robotics/обзоры/Старое.md
flowkit forget robotics старое --force
flowkit problems robotics
```

<!-- output -->
```
instance: robotics
path: обзоры/Старое.md
id: старое
forgotten: true
file_exists: false
still_used_by:
- обзор-dds (based_on)
instances:
- instance: robotics
  dangling_links:
  - note: обзор-dds
    relation: based_on
    target: старое
    reason: unknown_note
  broken_prose:
  - note: обзор-dds
    link: Старое.md
    line: 3
    reason: missing
...
```

`forget` already named who still uses the note, under `still_used_by`. Nothing was rewritten: the link stays in the map as `dangling_links` until you remove it, and the text keeps its link as `broken_prose`.

<!-- run -->
```sh
flowkit unlink robotics обзор-dds based_on старое
flowkit problems robotics
```

<!-- output -->
```
...
instances:
- instance: robotics
  broken_prose:
  - note: обзор-dds
    link: Старое.md
    line: 3
    reason: missing
...
```

`unlink` works although the target is gone. The last finding is in your text, so it goes when the line is corrected.
