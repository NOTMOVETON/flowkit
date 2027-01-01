# How does FlowKit merge maps and state of two branches?

FlowKit gives git a merge driver for its own files: maps, state parts and archives. It merges them by record and field instead of by line, so two branches conflict only where both changed the same field to different values. In a conflict the file stays valid YAML with our value in the disputed fields, git reports the merge as unfinished, and the error names each field with all three values. Notes, `flowkit.yaml` and `instance.yaml` are merged by git line by line, as always.

The way through a whole merge is in [How do I merge git branches with notes and state?](../scenarios/merge-branches.md).

## What setup-git writes

The command `flowkit setup-git` connects git with FlowKit. `flowkit init` does the same when the project lies in a git repository.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q -b main
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
printf '# Задержки\n\nШина CAN отвечает за 2 мс.\n' > robotics/latency.md
flowkit register robotics latency.md --about "Задержки шин"
flowkit set robotics works.noise title="Почему шумит энкодер" now="Собираю измерения"
-->

<!-- run -->
```sh
flowkit setup-git
cat .gitattributes
```

<!-- output -->
```
attributes: /home/you/wiki/.gitattributes
changed: false
files:
- robotics/archive/works.yaml
- robotics/map.yaml
- robotics/state/works.yaml
driver: 'o=$(flowkit merge-file -- %O %A %B %P 2>&1); s=$?; case $s in 126|127) o=''flowkit does not run here'';; esac; printf ''%%s\n'' "$o" >&2; case $s:$o in 0:*|1:*''code: merge_conflict''*) ;; *) git merge-file -L ours -L base -L theirs %A %O %B; echo "flowkit did not merge this file, so git merged it by line. Finish it by hand, or remove the cause and repeat in the top folder of the repository: git checkout --merge -- ''"%P"''" >&2; s=1;; esac; exit $s'
# FlowKit merges these files by record and field. The command setup-git keeps this list.
/robotics/archive/works.yaml merge=flowkit
/robotics/map.yaml merge=flowkit
/robotics/state/works.yaml merge=flowkit
# End of the FlowKit list.
```

| Where | What | Goes into git |
|---|---|---|
| `.gitattributes` in the project folder | One line for each map, state file and archive file of each instance, between two comment lines. Lines outside them are yours and stay untouched | Yes |
| `.gitignore` in the project folder | The line `.flowkit/`, if it lacks it; the answer then has `gitignore_updated`, or `gitignore_problem` if the file cannot be read | Yes |
| The local configuration of the repository | `merge.flowkit.name` and `merge.flowkit.driver`, the command that git calls | No, git never takes a command from a clone |

The list names files that may not exist yet, so the first work of a branch is covered. State parts that are [switched off](state-parts.md) and places outside the project are not in it. The extension of a broken instance may be unknown; then all YAML files that lie in its state and archive folders are listed.

- `connect`, `disconnect` and `upgrade` bring the list up to date when the project has one. After an `upgrade` that changed it the answer has `gitattributes_updated: true`. If it fails, the command is done all the same and the answer has `git_problem`; run `setup-git` again.
- Nothing else changes the list. Run `setup-git` yourself after you change `places` or switch a part on.
- The command can be repeated at any time; `changed: false` says that the list was right already.
- Without a git repository it gives `not_a_repository`. Other failures of git, or a call of git that takes longer than 30 seconds, give `git_failed` with the text of git.
- The project may be a folder inside a larger repository. `.gitattributes` then lies in the project folder, where git finds it as well.

**After a clone the second half is missing**, because git does not copy its configuration. git then silently merges by line. `flowkit status` shows `git_hint`, and the entry of the project has a section "Git needs a setup", as long as `.gitattributes` asks for the driver and this repository does not know it.

<!-- setup
git add -A && git commit -qm "Начало"
git config --local --remove-section merge.flowkit
-->

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
...
git_hint: '.gitattributes asks for the merge driver of FlowKit, but git does not know it on this machine, so maps and state would be merged line by line. Run: flowkit setup-git'
...
```

git starts `flowkit` through `PATH`. When it cannot be started, or cannot merge the file, for example because one side is no valid YAML or has a newer format, the same driver lets git merge the file by line. It prints the reason, `flowkit does not run here` for a missing program, and `flowkit did not merge this file, so git merged it by line`, and reports a conflict even if the lines fitted together, so that nobody commits the file unseen. Where they did not fit, the file has the [marks of git](#conflict-marks-in-a-file). Finish the file by hand, or remove the cause and repeat the merge with `git checkout --merge -- <file>`.

## What merges by itself

<!-- setup
flowkit setup-git
git checkout -qb experiment
flowkit set robotics works.noise open+="Какой датчик точнее?"
flowkit set robotics works.motors title="Выбрать моторы"
git commit -qam "Ветка"
git checkout -q main
flowkit state robotics
flowkit set robotics works.noise question="Откуда шум?" open+="Где экран?"
git commit -qam "Основная"
-->

The branch `experiment` added a question to the work and created a second work. In `main` somebody filled in other fields of the same work and added another question. By line this is a conflict; by field it is none:

<!-- run -->
```sh
git merge -q --no-edit experiment
flowkit state robotics
```

<!-- output -->
```
...
instance: robotics
state:
  works:
    noise:
      title: Почему шумит энкодер
      status: open
      question: Откуда шум?
      open:
      - Где экран?
      - Какой датчик точнее?
      now: Собираю измерения
      updated: '2026-12-31'
    motors:
      title: Выбрать моторы
      status: open
      updated: '2026-12-31'
```

Every field is compared in three versions: the common ancestor, ours (the branch you are on) and theirs (the branch you merge).

| What happened to a field | Result |
|---|---|
| Changed on one side only | That change |
| The same change on both sides | That value |
| A list changed on both sides | Our order, without what they removed, then what they added |
| A mapping changed on both sides | Merged key by key by the same rules |
| Changed differently on both sides | Conflict, except for the fields in the next table |
| A record deleted on one side and changed on the other | Conflict about the whole record |
| New records with different names | Both |

Some fields are bookkeeping, and FlowKit settles them:

| File | Field | Result of a double change |
|---|---|---|
| Works, living and closed | `updated`, `closed` | The later date |
| Map | `edition` of a note | The larger number |
| Map | `digest` of a note | That of the side with the larger edition, ours when they are equal |

**Order.** The order of works is the queue. Ours stays, unless only they changed it. New works of the other side stand after the one they followed there.

**Maps** are compared by the id of a note, not by its path. A note that was moved in one branch and described in the other keeps both changes. A change rule under `on_change` is one value and is not mixed from two.

**Digest and text.** When both branches edited a note, git merges the text, and the result matches neither digest. That is intended: the next check finds the note `changed`, and it is registered with a new edition like any other edit ([How does FlowKit notice a changed file](change-detection.md)).

**Closed works.** A work that one branch closed leaves `works.yaml` and appears in the archive file. If the other branch only read it, this merges without a question. If the other branch changed it, `works.yaml` has a conflict about the whole record, while the archive holds the closed one. Decide whether it is closed: then take the living record out, otherwise the archived one.

The rules apply to each file alone. FlowKit does not check during a merge what holds between files or records, for example that two branches together made a circle of `after`, or that a work was closed in one branch while the other gave it a child. `flowkit problems` lists such circles under `work_circles`, and names that lead to no work under `unknown_works`.

## A conflict

<!-- setup
git checkout -qb arm
flowkit state robotics
flowkit set robotics works.noise now="Меняю подшипник"
git commit -qam "Подшипник"
git checkout -q main
flowkit state robotics
flowkit set robotics works.noise now="Пишу отчёт"
git commit -qam "Отчёт"
-->

Both branches changed `now` of the same work:

<!-- run: fails -->
```sh
git merge -q arm
```

<!-- output -->
```
error:
  code: merge_conflict
  message: Both sides changed works.noise.now in robotics/state/works.yaml. Everything else is merged and these fields keep our values. Set them to what is right, or repeat with take.
  details:
    path: robotics/state/works.yaml
    conflicts:
    - field: works.noise.now
      base: Собираю измерения
      ours: Пишу отчёт
      theirs: Меняю подшипник
Auto-merging robotics/state/works.yaml
...
```

`field` is the path in the file, `base` the value of the common ancestor; `null` stands for a value that one side does not have. The file holds everything that could be merged, with **our** values in the fields under `conflicts`, and no conflict marks. So the instance goes on working, and the state can be read and changed at once.

Set the fields to what is right with the usual command, then finish the merge in git:

<!-- run -->
```sh
flowkit state robotics works.noise > /dev/null
flowkit set robotics works.noise now="Меняю подшипник, потом отчёт"
git commit -qam "Слияние"
```

<!-- output -->
```
instance: robotics
target: works.noise
status: changed
fields:
  now: Меняю подшипник, потом отчёт
```

If our values are right, only the last step is needed. git shows the file as unmerged until it is added, but it does not know which fields were in question: once the message of the merge is gone, nothing in the file names them. Read them before you commit; `git checkout --merge -- <file>` runs the merge of one file again and prints them anew.

A session gets `field_changed` for values that a merge or a change of the branch brought, because it has not seen them ([What does flowkit set guarantee?](set-state.md)). Look at the state first, as above.

Two conflicts in a map have special names:

| `field` | Meaning |
|---|---|
| `files.<path>.id` | Both branches registered the same new file, each under its own id. One of them has to go; correct links that name it |
| `files.<id>.path` | Both branches moved the same note, or registered two files under one id. The map must name the path where the file really lies |

## Conflict marks in a file

Without the driver git merges by line and may leave its marks `<<<<<<<` and `>>>>>>>` in a map or state file. Such an instance is [disabled as a whole](broken-instances.md) with the reason `unresolved_merge`: neither its map nor its state can be trusted. Other instances go on.

<!-- setup
git config --local --remove-section merge.flowkit
git checkout -qb cable
flowkit state robotics
flowkit set robotics works.noise now="Проверяю кабель"
git commit -qam "Кабель"
git checkout -q main
flowkit state robotics
flowkit set robotics works.noise now="Отчёт готов"
git commit -qam "Готово"
git merge -q cable || true
-->

<!-- run: fails -->
```sh
flowkit state robotics
```

<!-- output -->
```
error:
  code: broken_instance
  message: 'robotics is disabled: Unresolved git merge in robotics/state/works.yaml. In the project folder either run flowkit setup-git and then: git checkout --merge -- robotics/state/works.yaml. Or write the three versions (git show :1:./robotics/state/works.yaml, :2: and :3:; without the first, an empty file) into files of the project, run flowkit merge-file <base> <ours> <theirs> robotics/state/works.yaml and put the result in its place. If the marks are committed already, keep what is right in the file and delete the lines with the marks.'
...
```

The message names the ways out. The usual one sets the driver up and lets git repeat the merge of this file, which leaves either a merged file or a conflict without marks:

<!-- run -->
```sh
flowkit setup-git > /dev/null
git checkout --merge -- robotics/state/works.yaml > /dev/null 2>&1 || true
flowkit state robotics works.noise
```

<!-- output -->
```
instance: robotics
state:
  works.noise:
    title: Почему шумит энкодер
    status: open
    question: Откуда шум?
    open:
    - Где экран?
    - Какой датчик точнее?
    now: Отчёт готов
    updated: '2026-12-31'
```

The other way needs no driver: write the three versions into files of the project and call `merge-file` yourself, as in the next section.

FlowKit does not repair marks by itself and does not remove them. If you edit them out by hand, mind that a valid YAML file with one side lost looks healthy to FlowKit.

## merge-file

`flowkit merge-file <base> <ours> <theirs> <path>` is the command that git calls. `<path>` says which file this is, and thereby which rules apply; the content comes from the three versions, and the result replaces the content of `<ours>`. An empty version means that the file did not exist.

<!-- run -->
```sh
file=robotics/state/works.yaml
git show :1:$file > base.yaml
git show :2:$file > ours.yaml
git show :3:$file > theirs.yaml
flowkit merge-file base.yaml ours.yaml theirs.yaml $file --take theirs
cp ours.yaml $file && rm base.yaml ours.yaml theirs.yaml
git add $file && git commit -qm "Слияние"
```

<!-- output -->
```
path: robotics/state/works.yaml
taken: theirs
resolved:
- field: works.noise.now
  base: Меняю подшипник, потом отчёт
  ours: Отчёт готов
  theirs: Проверяю кабель
```

| Outcome | Exit code | Answer | `<ours>` |
|---|---|---|---|
| Everything merged | 0 | `path` | Merged |
| Conflict | 1 | `merge_conflict` with `path` and `conflicts` | Merged, our values in the disputed fields |
| Conflict with `--take ours` or `--take theirs` | 0 | `path`, `taken`, and the settled conflicts under `resolved` | Merged, the values of that side in the disputed fields |
| A version is no valid file of its kind | 1 | The error of the reader | Untouched |

`--take` settles only the fields in conflict; everything else is merged as before.

**What the command may touch.** It writes a file whose path another program gives it, so its paths are limited:

- `<path>` must be one of the files that `setup-git` lists for the project it lies in. Otherwise `invalid_path`, or `project_not_found` when it lies in no project.
- The three versions must lie in the same project, though not in `.git`, `.flowkit`, `.secrets` or in another project inside it, or be the temporary files `.merge_file_…` that git makes in the top folder of the repository. Otherwise `invalid_path`.
- No path may cross a symbolic link (`invalid_path`), and the folders of FlowKit in your home are refused.

The project need not be approved for this: the command gives no text of the project to an agent. An instance that cannot be loaded at the moment does not prevent the merge of its files, since the content shows whether it is a map or a list of works; another state file is then merged field by field by the general rules.

## Files that FlowKit does not merge

The driver covers the files that FlowKit writes with its own commands about notes and state. **`flowkit.yaml` and `instance.yaml` are not among them.** They are configuration that people and agents edit by hand, so git merges them by line, and only somebody who knows the intention can settle a conflict in them. A typical case: each branch connected an instance of its own, and both added a line at the same place.

<!-- setup
git checkout -qb fork
flowkit connect core robotics/arm
git add -A && git commit -qm "Рука"
git checkout -q main
flowkit connect core cooking
git add -A && git commit -qm "Кухня"
git merge -q fork || true
-->

<!-- run: fails -->
```sh
tail -n 7 flowkit.yaml
flowkit status
```

<!-- output -->
```
instances:
  - robotics
<<<<<<< HEAD
  - cooking
=======
  - robotics/arm
>>>>>>> fork
error:
  code: unresolved_merge
...
```

The code is `unresolved_merge` as well. With marks in `flowkit.yaml` the **whole project** is unavailable, with marks in an `instance.yaml` only that instance. The message says what to do, which is not what it says for maps and state: `setup-git` does not list these files, and `merge-file` refuses them with `invalid_path`. Open the file, keep what is right, which for connected instances is usually both lines, and take the marks out:

<!-- run -->
```sh
sed -i -e '/^<<<<<<< /d' -e '/^=======$/d' -e '/^>>>>>>> /d' flowkit.yaml
cat flowkit.yaml
flowkit setup-git > /dev/null
git add -A && git commit -qm "Слияние"
```

<!-- output -->
```
format: 2
description: Личная вики
instances:
  - robotics
  - cooking
  - robotics/arm
```

`setup-git` belongs to it, because `.gitattributes` is merged by line too, and its list should name the files of all instances that are connected now. Check the result with `flowkit status`, which names every instance that cannot be used, and with `flowkit rules <instance> --check` for an edited `instance.yaml`.
