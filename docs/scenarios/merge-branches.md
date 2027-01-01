# How do I merge git branches with notes and state?

Merge them with git as usual. Maps and state are merged by FlowKit, work by work and field by field, so branches that changed different things merge without a conflict. `flowkit init` sets this up in a git repository; a clone, or a project that became a repository later, needs `flowkit setup-git` once. When both sides changed the same field, you get a conflict that names the field and both values: set the field and `git add` the file.

The participants are you or an agent, with git. The goal: one branch that holds the works and notes of both. The starting state: the project is a git repository, `robotics.arm` has the work `расчёт`, and everything is committed.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
flowkit set robotics.arm works.расчёт title="Расчёт задержки" status=active
git add -A && git commit -qm "Start"
-->

## What makes git use FlowKit

Two things do it. `.gitattributes` names the files, and is committed like any file:

<!-- run -->
```sh
cat .gitattributes
git config --get merge.flowkit.driver | cut -d';' -f1
```

<!-- output -->
```
...
/robotics/arm/state/works.yaml merge=flowkit
...
# End of the FlowKit list.
o=$(flowkit merge-file -- %O %A %B %P 2>&1)
```

The last line of output is the beginning of the merge driver in the git configuration of this clone, which git does not copy to other clones. The driver runs `flowkit`, so the program must be on `PATH` where you merge. Without it, and when it cannot read one of the sides, git merges the file by line, says so and always reports a conflict: remove the cause and repeat the merge of that file with `git checkout --merge -- <file>`. `connect`, `disconnect` and `upgrade` keep the list in `.gitattributes` right; commit it with the rest.

## Branches that changed different things

On a branch `idea` an agent writes what it is doing and adds a work; on the main branch another one writes the question:

<!-- run -->
```sh
git switch -qc idea
flowkit set robotics.arm works.расчёт now="Считаю худший случай"
flowkit set robotics.arm works.запас title="Нужен ли запас?"
git commit -qam "Idea"
git switch -q -
flowkit set robotics.arm works.расчёт question="Укладываемся ли в 10 мс?"
git commit -qam "Question"
git merge -q idea -m "Merge idea"
flowkit state robotics.arm
```

<!-- output -->
```
...
    расчёт:
      title: Расчёт задержки
      status: active
      question: Укладываемся ли в 10 мс?
      now: Считаю худший случай
      updated: '<date>'
    запас:
      title: Нужен ли запас?
      status: open
...
```

Both fields of `расчёт` and the new work are there. Git alone would have had to merge these lines of YAML as text.

## Both changed the same field

<!-- run -->
```sh
git switch -qc waiting
flowkit set robotics.arm works.расчёт now="Жду замеров"
git commit -qam "Waiting"
git switch -q -
flowkit state robotics.arm works.расчёт > /dev/null
flowkit set robotics.arm works.расчёт now="Пишу отчёт"
git commit -qam "Report"
git merge waiting -m "Merge waiting" 2>&1 || true
```

<!-- output -->
```
...
error:
  code: merge_conflict
  message: Both sides changed works.расчёт.now in robotics/arm/state/works.yaml. Everything else is merged and these fields keep our values. Set them to what is right, or repeat with take.
  details:
    path: robotics/arm/state/works.yaml
    conflicts:
    - field: works.расчёт.now
      base: Считаю худший случай
      ours: Пишу отчёт
      theirs: Жду замеров
...
```

Git reports a conflict in the file. The file has no conflict marks: it is complete, valid and has our value, so FlowKit goes on working with it. Decide what is right, write it, and finish the merge:

<!-- run -->
```sh
flowkit set robotics.arm works.расчёт now="Жду замеров, потом отчёт"
git add robotics/arm/state/works.yaml && git commit -qm "Merge waiting"
git status --short
```

<!-- output -->
```
...
target: works.расчёт
status: changed
fields:
  now: Жду замеров, потом отчёт
```

`git status` prints nothing: the goal is reached. A `set` right after switching a branch or merging may answer `field_changed`, because the file differs from what the session last saw; read the answer and repeat.

To take one side for all conflicting fields at once, or for a conflict in a map, which `set` does not write, run the merge again on the three versions git keeps:

```sh
f=robotics/arm/state/works.yaml
git show :1:./$f > base.yaml; git show :2:./$f > ours.yaml; git show :3:./$f > theirs.yaml
flowkit merge-file --take theirs base.yaml ours.yaml theirs.yaml $f
cp ours.yaml $f && rm base.yaml ours.yaml theirs.yaml
git add $f
```

The versions must lie inside the project. `merge-file` writes the result into the second one.

## Note files and configuration

Git merges notes as the texts they are, and you resolve their conflicts as in any file. The map follows the newer edition of a note; when git had to combine two texts, the next `flowkit check` finds the note changed and `register` records the result. `flowkit.yaml` and `instance.yaml` are merged by git line by line too. If both branches connected an instance, git may leave its marks in `flowkit.yaml`, and until they are gone FlowKit refuses the whole project with `unresolved_merge`. Open the file, keep what is right, usually both lines, and delete the marks; `setup-git` and `merge-file` do not help with these two files.

What FlowKit keeps about this machine in `.flowkit/`, such as what sessions have seen, stays on it.

## In a clone without the setup

The same merge in a fresh clone, where the driver is not configured. The project entry and `flowkit status` say so. The first command imitates that clone:

<!-- run -->
```sh
git config --remove-section merge.flowkit
flowkit open | grep -A3 "^## Git needs a setup"
```

<!-- output -->
```
## Git needs a setup

.gitattributes asks for the merge driver of FlowKit, but git does not know it on this machine, so maps and state would be merged line by line. Run: flowkit setup-git
```

If you merge anyway and both sides changed neighbouring lines, git leaves its marks in the YAML file, and the instance is switched off:

<!-- run -->
```sh
git switch -qc third
flowkit state robotics.arm works.расчёт > /dev/null
flowkit set robotics.arm works.расчёт now="Проверяю"
git commit -qam "Check"
git switch -q -
flowkit state robotics.arm works.расчёт > /dev/null
flowkit set robotics.arm works.расчёт now="Отчёт готов"
git commit -qam "Ready"
git merge third -m "Merge third" 2>&1 || true
flowkit state robotics.arm 2>&1 || true
```

<!-- output -->
```
...
error:
  code: broken_instance
  message: 'robotics.arm is disabled: Unresolved git merge in robotics/arm/state/works.yaml. In the project folder either run flowkit setup-git and then: git checkout --merge -- robotics/arm/state/works.yaml. Or write the three versions (git show :1:./robotics/arm/state/works.yaml, :2: and :3:; without the first, an empty file) into files of the project, run flowkit merge-file <base> <ours> <theirs> robotics/arm/state/works.yaml and put the result in its place. If the marks are committed already, keep what is right in the file and delete the lines with the marks.'
...
```

Nothing is lost: git still has all three versions. Set the driver up and let git merge the file again:

<!-- run -->
```sh
flowkit setup-git
git checkout --merge -- robotics/arm/state/works.yaml 2>&1 || true
grep now robotics/arm/state/works.yaml
```

<!-- output -->
```
...
      ours: Отчёт готов
      theirs: Проверяю
...
    now: Отчёт готов
```

The file is merged by fields now. Only `now` was changed on both sides, so finish as above: `set`, `git add`, commit. `setup-git` can rewrite `.gitattributes`; commit that file too. All merge rules, including what happens when two branches register one file each, are [in the contract of merging](../contracts/merging.md).
