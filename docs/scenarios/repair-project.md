# How do I find out what is broken and repair it?

Run `flowkit status` in the project. It lists the instances that work, the ones that are switched off with the reason, and what else needs your hand. A fault in one instance switches off that instance alone. Most error messages name the command or the file to correct, and an agent can do most of the correcting after you agree. A damaged map or state file switches nothing off; `status` lists it under `damaged`.

You are the owner. An agent tells you that it cannot open `robotics.arm`. Somebody edited its `instance.yaml` by hand.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
printf '# Обзор DDS\n\nDDS передаёт сообщения без брокера.\n' > robotics/dds.md
printf '# Задержка\n\n5 мс\n' > robotics/arm/latency.md
flowkit register robotics dds.md
flowkit register robotics.arm latency.md
printf 'skils: {frame: false}\nrules: {file: rules.md}\n' >> robotics/arm/instance.yaml
-->

## Look at the project

<!-- run -->
```sh
cd ~/wiki
flowkit status
```

<!-- output -->
```
...
instances:
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Робототехника
broken:
- address: robotics.arm
  path: robotics/arm
  extension: null
  reason:
    code: invalid_fields
    message: 'Invalid fields in robotics/arm/instance.yaml: unknown skils.'
...
```

`robotics` works as before. `reason` names one fault. For the configuration of one instance ask for all of them:

<!-- run -->
```sh
flowkit rules robotics.arm --check
```

<!-- output -->
```
instance: robotics.arm
file: /home/you/wiki/robotics/arm/instance.yaml
valid: false
problems:
- code: invalid_fields
  message: 'Invalid fields in robotics/arm/instance.yaml: unknown skils.'
...
- code: missing_file
  message: rules names rules.md, which does not exist
...
```

## Correct it and check

Correct the file, or tell an agent to: here the misspelt key goes and the missing rules file is written.

<!-- run -->
```sh
sed -i '/^skils:/d' robotics/arm/instance.yaml
printf 'Отвечай по-русски.\n' > robotics/arm/rules.md
flowkit rules robotics.arm --check
flowkit status
```

<!-- output -->
```
instance: robotics.arm
file: /home/you/wiki/robotics/arm/instance.yaml
valid: true
problems: []
...
broken: []
...
```

The goal is reached: `valid: true`, `broken` is empty, and no `damaged`, `warnings`, `secrets`, `git_hint` or `source_hint` section asks for more. No restart is needed; every command reads the files anew.

## When git left a conflict

A map or a state file with conflict markers switches its instance off:

<!-- run -->
```sh
cp robotics/map.yaml ~/map.bak
sed -i 's/^files:/<<<<<<< HEAD\nfiles:\n=======\nfiles:\n>>>>>>> other/' robotics/map.yaml
flowkit status
cp ~/map.bak robotics/map.yaml
```

<!-- output -->
```
...
- address: robotics
  path: robotics
  extension: core
  reason:
    code: unresolved_merge
    message: 'Unresolved git merge in robotics/map.yaml. In the project folder either run flowkit setup-git and then: git checkout --merge -- robotics/map.yaml. Or write the three versions (git show :1:./robotics/map.yaml, :2: and :3:; without the first, an empty file) into files of the project, run flowkit merge-file <base> <ours> <theirs> robotics/map.yaml and put the result in its place. If the marks are committed already, keep what is right in the file and delete the lines with the marks.'
...
```

Follow one of the ways of the message. `flowkit setup-git` once in each clone keeps most such conflicts from arising. `flowkit.yaml` and `instance.yaml` are not merged by FlowKit, and the message says so: open the file, keep what is right, delete the marks, `git add` it. [How FlowKit merges](../contracts/merging.md).

## When a map or a state file is damaged

A map or a state file with another fault than conflict marks does not switch its instance off. `status` lists the instance as working and the file under `damaged`:

<!-- run -->
```sh
echo 'extra: 1' >> robotics/map.yaml
flowkit status
cp ~/map.bak robotics/map.yaml
```

<!-- output -->
```
...
broken: []
extensions: []
damaged:
- address: robotics
  code: invalid_map
  message: 'robotics/map.yaml: Invalid fields in the map: unknown extra.'
...
```

The message names the file and the fault. Until it is corrected, commands on the notes of this instance are refused, for a state file those on its works or documents. `flowkit open <address>` says "Not available" where the works would stand. Correct the named place, or restore the file from git. [What goes on without the file](../contracts/broken-instances.md#what-does-not-disable-an-instance).

## When the whole project stops

A `flowkit.yaml` that cannot be read stops every command, because without it there is no project to speak of:

<!-- run: fails -->
```sh
cp flowkit.yaml ~/flowkit.bak
printf 'extensions: [\n' >> flowkit.yaml
flowkit status
```

<!-- output -->
```
error:
  code: invalid_yaml
...
  details:
    source: flowkit.yaml
```

Correct the line the message names, or restore the file from git.

## What you see and what to do

| What you see | What to do |
|---|---|
| `project_not_approved` | look at the project, then run `flowkit allow` in its folder |
| `code_not_approved` | run the `flowkit approve` command of the message |
| `human_required` | run the command of the message yourself, in a terminal |
| `extension_not_installed` | `flowkit sync`, or `flowkit install <source>` when the project names no source |
| `sync_failed`, or a `source_hint` | the project names a folder of one machine: [correct the source](open-project-elsewhere.md) |
| `path_not_approved` | run the command of the message: `flowkit allow-path` for a path in `instance.yaml`, `flowkit approve --path` for an extension folder; or correct the path |
| a broken instance with `invalid_…` or `missing_file` | `flowkit rules <address> --check`; for a moved folder, [the commands of the message](nest-instance.md) |
| `unresolved_merge` | for a map or a state file finish the merge as the message says; in `flowkit.yaml` and `instance.yaml` settle it by hand |
| `damaged` in `status`, `invalid_map`, `invalid_state`, or works that are "Not available" | correct the map or the state file that the message names, or restore it from git |
| `warnings` above the list of instances | the file with the instructions of the project cannot be read, so nothing can be opened: restore it, or correct `instructions` in `flowkit.yaml` |
| `secret_missing`, `secret_not_granted` | run the command of the message: [giving a key](give-secret.md) |
| `lost_addresses` or dangling links in `flowkit problems --all` | run the `relink` command it names |
| `claimed_twice` in `flowkit problems --all` | two maps have the same file; run the command under `resolve` |
| `changed`, `missing`, `changed_outside` | somebody worked on a file outside FlowKit: [decide what to keep](decide-on-outside-edit.md) |
| a git hint under `git_hint` | `flowkit setup-git` |
| a note is not found, or a search says that chunks are waiting | `flowkit index sync`; if that does not help, `flowkit index rebuild` |
| an agent has forgotten what it was told | start a new session, or tell it to run `flowkit reset` and `flowkit open` |
| `incompatible_store` | the project was used by a newer FlowKit: [upgrade the program](upgrade-flowkit.md) |

`flowkit problems --all` is also the list of smaller things: files without a map entry, links that lead nowhere, folders without a description, needs for secrets that are not met. [What is checked](../contracts/problems.md).

## The folder .flowkit

`.flowkit/` of a project holds what only this machine remembers. You may delete it to get rid of a damaged database, and it costs this:

| Kept | Lost with `.flowkit/` |
|---|---|
| notes, maps, state, rules | what each session has received: all texts are sent again, and the first overwrite of a filled field is refused once with `field_changed` |
| approvals and secret permissions, which live in your user folder | assignments, notices and what sessions follow |
| | copies for `revert`, until the next check makes new ones for unchanged notes |
| | the search index, which is rebuilt |
| | the record of running programs, so a second start is not refused |
| | answers kept for `--request-id`, so a repeated call runs again |

Do not delete it while a session is working. A note that was edited before the next `flowkit check` can then no longer be reverted:

<!-- run: fails -->
```sh
cp ~/flowkit.bak flowkit.yaml
printf '\nЕщё строка.\n' >> robotics/dds.md
rm -r .flowkit
flowkit revert robotics dds
```

<!-- output -->
```
error:
  code: no_shadow
  message: This machine has no copy of the registered text of dds.md. Look in git, or accept the current text.
...
```

FlowKit repairs no text and guesses no intent: it reports, and it changes a file only by a command that says so. Arguments: [`status`](../reference/commands/project.md#status), [`rules`](../reference/commands/settings.md#rules), [`problems`](../reference/commands/notes.md#problems), [`index`](../reference/commands/search.md#index).
