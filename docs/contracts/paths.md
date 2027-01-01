# Which paths may FlowKit read and write?

FlowKit reads and writes inside the folder of the project and in its own folders of the user. A path that is written in a configuration file may lead outside the project only after a person has approved that path for this project. A path that an agent passes to a command can never leave the instance or the project it belongs to. Before each check all symbolic links are followed, so a link does not widen anything.

## The three places

| Place | Read | Written |
|---|---|---|
| The project: the folder with `flowkit.yaml` and everything below it | yes, after the approval of the project | yes: notes stay with the agents, FlowKit writes its own files; [Which folders and files does FlowKit use, and what goes into git?](folders-and-files.md) lists them |
| FlowKit's folders of the user: `~/.config/flowkit`, `~/.local/share/flowkit`, `~/.cache/flowkit` | only by FlowKit for itself | only by commands for a person and for its caches |
| Everything else | only paths that a person approved | only when an instance keeps its state or archive in an approved folder |

The folders of the user follow `XDG_CONFIG_HOME`, `XDG_DATA_HOME` and `XDG_CACHE_HOME`. If `FLOWKIT_HOME` is set, all three lie below it as `config`, `data` and `cache`.

The project is found from the current folder upwards: the nearest folder with a `flowkit.yaml` counts. `--root` names the folder of the project itself; a folder below a project is not accepted there.

## Paths in configuration files

These places of a project may name a path. Each is relative to the folder of the file it is written in; absolute paths are allowed too.

| Written in | Field | If the path cannot be used |
|---|---|---|
| `flowkit.yaml` | `instructions: {file: …}` | `open` answers with the error, also for every instance; `status` shows it under `warnings` |
| `flowkit.yaml` | `path` of an extension: a working folder | the instances of this extension are disabled |
| `flowkit.yaml` | `source` of an extension: a folder | `sync` reports this extension as failed |
| `instance.yaml` | `rules`, `add` and `replace` with `{file: …}`, `template` of a type | this instance is disabled |
| `instance.yaml` | `places`: `state`, `archive` | this instance is disabled |
| `instance.yaml` | `project`: `code`, `docs`, `rules` | only a warning; the instance works without this fact |

[What happens to a project when one instance is broken?](broken-instances.md) describes the disabled instance. The fields themselves are described in [What may stand in instance.yaml?](instance-yaml.md) and [What may stand in flowkit.yaml?](flowkit-yaml.md)

A path that leads outside without an approval is refused with `path_not_approved`. The message names the real target and the command that a person has to run:

<!-- setup
mkdir wiki shared && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit connect core robotics/arm >/dev/null
echo "Все величины в СИ." > ../shared/rules.md
-->
<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
rules: {file: ../../../shared/rules.md}
```

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
...
broken:
- address: arm
  path: robotics/arm
  extension: core
  reason:
    code: path_not_approved
    message: 'rules points outside the project: /home/you/shared/rules.md. A person can approve it with: flowkit allow-path /home/you/shared/rules.md'
...
```

After the approval the next command uses the file:

<!-- run -->
```sh
flowkit allow-path ../shared/rules.md
flowkit rules arm
```

<!-- output -->
```
Let this project use this file outside it:
  project: /home/you/wiki
  path: /home/you/shared/rules.md

Type yes to go on: yes
root: /home/you/wiki
path: /home/you/shared/rules.md
allowed: true
instance: arm
...
```

`flowkit revoke-path` takes the approval back, and the instance is disabled again from the next command on. The file itself is not touched. How long an approval holds is in [What must a person approve, and how long does it hold?](approvals.md)

If the path does not exist yet, the message names the nearest folder above it that exists. If that folder would contain the project itself, it proposes to create the missing folder or file first, because an approval of such a folder would open far too much. A missing file is proposed as an empty one (`touch`), to be filled by you. Here an archive is meant to lie outside:

<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
places: {archive: ../../../store/arm}
```

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
...
    message: 'places archive points outside the project: /home/you/store/arm. A person can approve it with: mkdir -p /home/you/store/arm && flowkit allow-path /home/you/store/arm'
...
```

A working folder outside the project may be approved with `flowkit approve --path <folder>` instead, which also lets its code run.

## Paths that no approval opens

- **FlowKit's folders of the user.** They hold approvals, secrets and installed extensions. A configured path into them is refused with `invalid_path`, and `allow-path` refuses them too:

<!-- run: fails -->
```sh
flowkit allow-path "$FLOWKIT_HOME/config"
```

<!-- output -->
```
error:
  code: invalid_path
...
```

- **A folder named `.secrets`.** Its files would be given to agents as rules or texts. Any configured path with such a folder in it is refused, inside the project and outside:

<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
rules: {file: ../../.secrets/service-key}
```

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
...
    code: invalid_path
    message: rules names a file in .secrets. Its content would be given to agents, so no configured path may lead there.
...
```

- **Service folders as an instance.** An instance cannot lie in `.git`, `.flowkit` or `.secrets`.
- **State and archive in a foreign place of the project.** `places` must lie inside the folder of the instance or in an approved folder outside the project. Another folder of the same project is refused with `invalid_instance`, because it could belong to another instance. A folder that another instance already uses is refused with `invalid_location`.

## Paths that an agent passes

Commands take the folder of an instance, paths of notes, new paths in `move` and folders of a layout. Such a path is relative to its owner, which is the project for a folder of an instance and the instance for a note. It is written with `/`. An absolute path, `..`, a backslash and a control character are refused with `invalid_path`, an empty path with `schema_validation`:

<!-- setup
printf 'format: 1\nextension: core\n' > robotics/arm/instance.yaml
ln -s ../../../shared robotics/arm/out
-->
<!-- run: fails -->
```sh
flowkit register arm ../../../shared/rules.md
```

<!-- output -->
```
error:
  code: invalid_path
  message: 'The note path must stay inside its owner: ''../../../shared/rules.md''.'
  details:
    path: ../../../shared/rules.md
```

`flowkit allow-path` does not change this. It opens a path for the configuration, never for the notes of an instance.

A symbolic link inside the instance is no way around: a file that is reached through a link is not a note.

<!-- run: fails -->
```sh
flowkit register arm out/rules.md
```

<!-- output -->
```
error:
  code: missing_file
  message: No regular file at out/rules.md in arm.
  details:
    path: out/rules.md
```

A command that an agent may call writes outside the project in two cases only. One is named above: state and archive in an approved folder. The other is `setup-git`, which puts [two lines about the merge driver](merging.md) into the configuration of the git repository that the project lies in; that repository may begin above the project. Commands that name a file outside the project on purpose, such as `install` and `set-secret --from-file`, are [for a person](human-commands.md). `validate` reads any folder that it is given and writes nothing.

## How files are opened and written

These rules hold for every file that FlowKit opens, also inside the project:

| Rule | Error |
|---|---|
| Every folder on the way and the file itself are opened without following a link, after the target was resolved. A link that is put there between the check and the use is not followed. | `invalid_path`; `missing_file` for a note |
| Only regular files are read: no device, pipe or socket | `invalid_path` |
| `flowkit.yaml`, `instance.yaml` and files with rules or texts must have a single hard link, because a second name could lie anywhere | `invalid_path`; `invalid_project` for `flowkit.yaml` |
| A file has at most 16 MiB (16,777,216 bytes) | `file_too_large` |
| Text is UTF-8 | `invalid_utf8` |

A file is written as a whole: FlowKit writes a new file next to the old one and then puts it in its place. Another program sees the old content or the new one, never a part. A file that is replaced keeps its permissions. A new file gets the mode 0600 and a new folder 0700, so other users of the machine cannot read them until the owner changes that.

## What is not guaranteed

- **Agents' own tools are not guarded.** An agent edits notes with its editor and may run a shell. FlowKit checks only what goes through FlowKit; limits for the rest belong to the agent environment.
- **Code of extensions is not confined.** An operation or a program runs with the rights of the user and can open any file they can. That is why code [needs an approval](approvals.md).
- **A link in the text of a note is only text.** Prose may name any path. FlowKit does not open what lies outside the project for it.
