# What happens to a project when one instance is broken?

Only this instance is disabled. The project, the other instances and their commands keep working. FlowKit loads every instance by itself; one that cannot be loaded is listed with the reason, and every command on it answers `broken_instance` with the same reason until the cause is gone. Nothing has to be switched on again afterwards: the next command loads the instance anew.

## How a broken instance shows itself

In this project the owner has misspelt a field in `instance.yaml` of `robotics.arm`:

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect core robotics >/dev/null
flowkit connect core robotics/arm >/dev/null
flowkit connect reading-list robotics/reading >/dev/null
echo "# Привод" > robotics/arm/drive.md
echo "# DDS" > robotics/dds.md
flowkit register robotics.arm . >/dev/null
flowkit register robotics . >/dev/null
flowkit link robotics dds about robotics.arm:drive >/dev/null
-->
<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
ruls: Все величины в СИ.
```

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
root: /home/you/wiki
approved: true
...
instances:
- address: robotics
...
- address: robotics.reading
...
broken:
- address: robotics.arm
  path: robotics/arm
  extension: null
  reason:
    code: invalid_fields
    message: 'Invalid fields in robotics/arm/instance.yaml: unknown ruls.'
...
counts:
  instances: 2
  broken: 1
  notices: 0
```

`extension` is `null` if the file could not be read far enough to know it. In the entry of the project the instance stands in the list as disabled, so an agent sees it at the start of a session:

<!-- run -->
```sh
flowkit open
```

<!-- output -->
```
...
- `robotics.arm` — unknown extension — disabled: Invalid fields in robotics/arm/instance.yaml: unknown ruls.
...
```

A command on this instance is refused, and nothing changes:

<!-- run: fails -->
```sh
flowkit open robotics.arm
```

<!-- output -->
```
error:
  code: broken_instance
  message: 'robotics.arm is disabled: Invalid fields in robotics/arm/instance.yaml: unknown ruls.'
  details:
    address: robotics.arm
    reason:
      code: invalid_fields
...
```

## What works and what does not

| Works | Is refused or left out |
|---|---|
| every command on the other instances, also on one that lies inside the broken one or around it | every command on the broken instance except those in the next table |
| links to its notes stay in the maps of others; `links` shows them with `problem: broken_instance`, and `problems` lists them | reading its notes through such a link |
| a pinned edition that it needs is still kept | `search` leaves its notes out |
| registering in the instance around it: the folder of the broken one stays its own | its events and change rules |

For the broken instance itself these commands work:

| Command | Purpose |
|---|---|
| `rules <address> --check` | reads its file as it is now and lists what is wrong in it, not only the first mistake |
| `disconnect <address>` | takes it out of the project; the folder stays |
| `revoke-secret`, `service-disable` | a person can still withdraw what they allowed |

<!-- run -->
```sh
flowkit links robotics dds
flowkit rules robotics.arm --check
```

<!-- output -->
```
instance: robotics
note: dds
outgoing:
- relation: about
  note: robotics.arm:drive
  problem: broken_instance
incoming: []
instance: robotics.arm
file: /home/you/wiki/robotics/arm/instance.yaml
valid: false
problems:
- code: invalid_fields
  message: 'Invalid fields in robotics/arm/instance.yaml: unknown ruls.'
...
```

After the correction the instance is there again, with its notes, links and state:

<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
rules: Все величины в СИ.
```

<!-- run -->
```sh
flowkit links robotics dds
```

<!-- output -->
```
instance: robotics
note: dds
outgoing:
- relation: about
  note: robotics.arm:drive
  type: note
  path: robotics/arm/drive.md
incoming: []
```

## Reasons

| Code | Cause | Repair |
|---|---|---|
| `extension_not_installed` | the declared version is missing on this machine | a person runs the command in the message: `flowkit sync` if the project records the source, else `flowkit install <source>` |
| `extension_not_declared` | `flowkit.yaml` does not name the extension of the instance | restore the declaration, or disconnect and connect |
| `extension_mismatch` | the working folder that the project names now holds an extension with another id | correct the path or the id |
| `extension_integrity` | the installed copy holds something foreign | install the extension again from its source |
| `core_incompatible` | the extension needs another version of Core | install another version of the extension, or upgrade FlowKit |
| `invalid_yaml`, `invalid_fields`, `invalid_instance` | `instance.yaml` cannot be read, or a field is unknown or has a wrong form | correct the file |
| `invalid_replacement`, `invalid_use`, `unknown_setting`, `schema_validation` | a local rule or setting does not fit the extension | correct the file; see [Which text wins, and what can an instance not change?](local-rules.md) |
| `missing_file` | a file named in `instance.yaml` does not exist, or the folder of the instance is gone | restore it, or see the next section |
| `path_not_approved`, `invalid_path` | a configured path leads outside or to a forbidden place; see [Which paths may FlowKit read and write?](paths.md) | a person approves the path, or correct it |
| `invalid_location` | the state or archive lies in a place of another instance; the one that reaches into it is disabled | choose other `places` |
| `unresolved_merge` | a map or a state file still has the marks of a git conflict | the message has the commands; see [How does FlowKit merge maps and state of two branches?](merging.md) |

If the extension is used from its folder, a mistake in this folder disables all its instances with the error of that mistake. So an extension in work can stop its own instances, but no others.

## When the folder is gone

A folder that was renamed, moved or deleted without FlowKit leaves an entry in `flowkit.yaml` that leads nowhere. FlowKit then looks in the project for an unconnected folder with an `instance.yaml`. If it finds one that may be the lost one, the message has the commands for it:

<!-- run -->
```sh
mkdir archive
mv robotics/reading archive/reading
flowkit status
```

<!-- output -->
```
...
broken:
- address: robotics.reading
  path: robotics/reading
  extension: null
  reason:
    code: missing_file
    message: 'robotics/reading has no instance.yaml. The folder seems to have moved to archive/reading. Tell FlowKit with: flowkit disconnect robotics.reading && flowkit connect reading-list@1.0.0 archive/reading'
...
```

It is a guess, because the project does not record which extension the lost folder had. FlowKit changes nothing by itself. A folder with the same name comes first, at most five are named, and the search stops after 20,000 folders. Folders that begin with a dot and `node_modules` are left out. If nothing is found, the message says that the folder was deleted or moved and names `disconnect` alone:

<!-- run -->
```sh
rm -r archive
flowkit status
```

<!-- output -->
```
...
    message: 'robotics/reading has no instance.yaml: the folder was deleted or moved. Restore it, or remove the instance with: flowkit disconnect robotics.reading'
...
```

## What does not disable an instance

- **A missing fact of the project.** If `project.code`, `project.docs` or `project.rules` names a folder that does not exist or is not approved, the instance works, and `status` lists a warning for it. Only a skill that requires this fact cannot be opened.
- **A damaged map.** With an error in `map.yaml` the commands on notes of this instance answer `invalid_map`; its skills and state still work, and the instance is not listed as broken. A damaged file of the state stops the commands on that state in the same way. A damaged file of works also stops `forget`, a new `--id`, `relink` and the handover of notes between instances with `invalid_state`, in the whole project, because FlowKit cannot tell which notes the works name ([Which kinds of state are there](state-parts.md)). The marks of a git conflict in either of them are the exception from the table above.
- **Code without approval.** The skills work, only the operations are refused with `code_not_approved`.

## What stops the whole project

Some mistakes cannot be assigned to one instance. Then every command that needs the project answers with the error:

| Code | Cause |
|---|---|
| `invalid_project` | `flowkit.yaml` has an unknown form, or two instances have the same address |
| `invalid_yaml`, `invalid_fields` | `flowkit.yaml` cannot be read, or it has an unknown field |
| `invalid_name`, `invalid_path`, `invalid_version`, `schema_validation` | a value in `flowkit.yaml` has a wrong form: a name, the folder of an instance, a version, or a setting under `search` |
| `project_not_approved` | nobody has [approved](approvals.md) the project here |

<!-- run: fails -->
```sh
printf 'format: 2\ninstances: [robotics/arm, humanoid/arm]\n' > flowkit.yaml
flowkit status
```

<!-- output -->
```
error:
  code: invalid_project
  message: Two instances have the address arm. Give one a name.
  details:
    address: arm
```

`flowkit.yaml` is small and is changed mostly by commands, so git is the shortest way back.

Why the border runs around the instance is explained in [Почему сломанный экземпляр отключается один?](../decisions/broken-instance-alone.md)
