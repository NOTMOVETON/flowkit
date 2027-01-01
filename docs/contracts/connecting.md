# What do connect and disconnect change, and what never?

`connect` turns a folder of the project into an instance: it adds a few files of FlowKit where they are missing and an entry in `flowkit.yaml`. `disconnect` removes the entry and leaves the folder as it is. Neither of them ever changes, moves or deletes a note or another file that was in the folder before. A connection that is refused leaves no trace.

Both are commands that agents may call; the texts of Core tell them to ask the owner first. Both need an approved project, and both hold the lock of the project, so two of them never run at the same time.

## What connect needs

`flowkit connect <extension> <folder> [--name <name>] [--description <text>]`

| Argument | Accepted |
|---|---|
| `extension` | `core`; an id; `<id>@<version>`; or the path of a [working folder](../concepts/working-mode.md), relative to the project, such as `./my-extension` |
| `folder` | a path relative to the project; the folder is created if it is missing. `.` is the project itself |
| `name` | the last part of the address; without it the name of the folder, and for `.` the id of the extension |
| `description` | one line that lists show for the instance |

An id without a version means the version that the project already declares, otherwise the newest one installed here. A working folder has no fixed version and is not copied: every command reads it as it is then. All instances of an extension in a project share one version. The extension must be installed; its code does not have to be approved, because connecting runs nothing.

## What connect writes

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect core robotics >/dev/null
mkdir -p robotics/reading/sources
echo "# DDS" > robotics/reading/sources/dds.md
-->
<!-- run -->
```sh
flowkit connect reading-list robotics/reading --description "Что прочитать о роботах"
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
extension: reading-list@1.0.0
reconnected: false
initialize: robotics.reading.initialize
notices:
- code: existing_content
  message: The folder already had files. Nothing was moved; describe its folders and notes in the map.
```

<!-- run -->
```sh
cat flowkit.yaml robotics/reading/instance.yaml robotics/reading/map.yaml
ls robotics/reading
```

<!-- output -->
```
format: 2
description: Личная вики
instances:
  - robotics
  - robotics/reading
extensions:
  reading-list:
    version: 1.0.0
    source: /home/you/flowkit/examples/extensions/reading-list
    digest: <digest>
format: 1
extension: reading-list
description: Что прочитать о роботах
format: 1
folders:
  sources:
    about: Texts that were read, one note for each
  summaries:
    about: Summaries, one for each source and question
files: {}
instance.yaml
map.yaml
sources
state
```

| Written | Only if |
|---|---|
| `instance.yaml` in the folder | there is none yet |
| `map.yaml` in the folder, with the folders that the extension proposes and without notes | there is none yet |
| the folder for the state | the extension has state |
| the instance in `flowkit.yaml` | always; this comes last |
| the extension with version, source and digest in `flowkit.yaml` | the project does not declare it yet |
| the list of FlowKit files in `.gitattributes` | the project uses the merge driver of FlowKit |

Everything else in `flowkit.yaml` stays, comments too. The proposed folders are only described in the map: `summaries` appears when the first note is put there. Files that were in the folder are not registered. The skill named in `initialize` helps to do that.

## The answer of connect

| Field | Meaning |
|---|---|
| `address`, `path`, `extension` | the new instance |
| `reconnected` | `true` if the folder already had an `instance.yaml` |
| `working` | `true` for an extension used from its folder; otherwise absent |
| `initialize` | the skill to open next |
| `initialize_from` | present if that skill is the one of Core for an extension without its own: open it with `--from` this address |
| `addresses_changed` | old and new addresses of instances that now lie inside this one, and of this one if [its folder was moved](#connecting-a-folder-that-was-moved) |
| `stale_references` | for each old address, how many references still use it; see [What happens to references when the address of an instance changes?](changed-addresses.md) |
| `transferred` | notes in the folder that belonged to the instance around it and were taken over; `transfer_problem` says why that failed. See [What does a note keep when it moves to another instance?](notes-changing-instance.md) |
| `not_checked` | damaged files and broken instances whose references could be neither counted nor corrected, as `{instance, problem}`; only together with `addresses_changed` or `transferred` |
| `notices` | what is worth knowing; nothing in it is an error |

The notices are:

| Code | Meaning |
|---|---|
| `existing_content` | the folder already had files of somebody. Files of FlowKit, a file with rules that holds only the line about FlowKit, names that begin with a dot, empty folders, folders of other instances and what git ignores do not count |
| `existing_place` | a folder with the name of the state or the archive existed before and now also holds files of FlowKit. Name [other places](instance-yaml.md) if that is not wanted |
| `code_not_approved` | the operations of the extension do not run yet; the message names the command for the person |
| `missing_fact` | a skill needs a fact of the project, such as the folder with the code, that `instance.yaml` does not name |

A problem in the local rules that does not stop the instance is listed here with its own code.

## Connecting a folder that was moved

What this machine remembers about an instance is kept by its folder: [what binds sessions](bindings.md), events that were not told yet, [marks of edits from outside](change-detection.md), [notices](dependents.md), and what [change rules](change-rules.md) have done. If you moved the folder and connect it at the new place, all this goes along. FlowKit recognizes the move only when all of these hold:

- the folder has at least one note, and its map has the same ids with the same registered texts as the map of another folder when FlowKit last looked at that one;
- that other folder belonged to the same extension and has no `instance.yaml` any more, whether it was disconnected or not;
- exactly one folder fits.

Otherwise nothing is handed over, and the instance begins anew for every session. So a copy beside its original takes nothing, and neither does a new instance in which the same notes are registered again. FlowKit looks at a folder when it is connected, and at each `open`, `check`, `register`, `accept`, `revert` and `follow`.

The same commands recognize a folder whose path was corrected by hand in `flowkit.yaml`, or came corrected with `git pull`. Until the first of them runs there, notices are not shown and bound sessions hear nothing.

If the address is another one now, `addresses_changed` names it, and `stale_references` counts what [`relink`](changed-addresses.md) has to correct. Run it also when the count is 0 and a note has an unregistered edit: `relink` brings the copies along that `revert` needs.

Not taken along are the fields of the state that a session has seen, so its next `set` there may answer [`field_changed`](set-state.md) once; running programs and [services](services.md); and [permissions for secrets](secret-grants.md).

## Connecting a folder again

If the folder has an `instance.yaml`, it is taken as it is, with all local rules, the map and the state. Only a given `--description` replaces the one in the file. The answer has no `notices` then, also not about code without approval; `flowkit status` and `flowkit extensions` show the present state. So a disconnected instance comes back complete:

<!-- setup
flowkit register robotics.reading . >/dev/null
flowkit disconnect robotics.reading >/dev/null
-->
<!-- run -->
```sh
flowkit connect reading-list robotics/reading
flowkit map robotics.reading
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
extension: reading-list@1.0.0
reconnected: true
initialize: robotics.reading.initialize
instance: robotics.reading
...
files:
- path: sources/dds.md
  id: dds
  type: note
  edition: 1
```

The file decides which extension the folder belongs to. Another one is refused, because map, state and rules were made for the first:

<!-- run: fails -->
```sh
flowkit disconnect robotics >/dev/null
flowkit connect reading-list robotics
```

<!-- output -->
```
error:
  code: extension_mismatch
  message: robotics is an instance of core, not reading-list.
  details:
    path: robotics
    expected: reading-list
    actual: core
```

## When connect is refused

These conditions are checked before anything is written, so after each of these errors all files and folders are as before. Correct the cause and call the command again.

| Code | Condition |
|---|---|
| `extension_not_installed` | the extension or version is not installed; the message has the command for a person |
| `extension_mismatch` | the project declares another version, or the folder belongs to another extension |
| `already_connected` | the folder is an instance already |
| `invalid_name` | the name has other characters than letters, digits, `_` and `-`; the message proposes one |
| `invalid_project` | another instance has this address already |
| `invalid_path` | the folder lies outside the project or in `.git`, `.flowkit` or `.secrets`, or is a symbolic link |
| `path_not_approved` | a working folder outside the project is not approved |
| `invalid_location` | the state or archive would lie in a place of another instance |
| `project_not_approved` | the project has no approval |

An existing `instance.yaml` with a mistake in it is refused with the error of that mistake. The same holds if the connection would break another instance: a working project never gets worse by `connect`.

<!-- run: fails -->
```sh
flowkit connect reading-list "robotics/мои книги"
```

<!-- output -->
```
error:
  code: invalid_name
  message: Use letters, digits, '_' and '-' for name of instance robotics/мои книги (choose one with name:), not 'мои книги'; 'мои-книги' would do.
...
```

The folder may keep its name; `--name books` gives the instance another one.

## What disconnect does

`flowkit disconnect <address> [--merge-into-parent]` removes the entry of the instance from `flowkit.yaml`. It also works for a broken instance and for one whose folder is gone.

<!-- setup
flowkit connect core robotics >/dev/null
-->
<!-- run -->
```sh
flowkit disconnect robotics.reading
ls robotics/reading
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
connected: false
notes_left:
  count: 1
  now_unregistered_in: robotics
  hint: The notes keep their entries only in map.yaml of the folder. Connect it again to use them, or connect and then disconnect with merge_into_parent.
extension_removed: reading-list
instance.yaml
map.yaml
sources
state
```

| Field | Meaning |
|---|---|
| `extension_removed` | the extension whose declaration left `flowkit.yaml`, because nothing else used it. It stays installed for the user |
| `notes_left` | number of notes whose entries now stand only in the `map.yaml` of the folder. `now_unregistered_in` is the instance around it, which from now on sees them as files without an entry |
| `transferred` | with `--merge-into-parent`: how many notes and references went to the instance around it |
| `services_left` | programs of the instance that a person handed to the [service manager](services.md). They are not stopped: `programs`, and `commands` with which the person removes each service. Absent when there are none |
| `addresses_changed`, `stale_references` | as for `connect`: instances inside the removed one get shorter addresses |
| `not_checked` | as for `connect` |

The declaration of the extension stays while another instance belongs to it, while a route leads to it as `ext:<id>.<skill>`, and while the file of a broken instance cannot be read, because then nobody knows what it uses.

With `--merge-into-parent` the instance around the folder takes the notes over with their ids, links and editions. This needs an instance around it that works, otherwise the command answers `invalid_request`. The instance itself has to work too, otherwise the answer is `broken_instance`. In both cases nothing changes, and `disconnect` without the option is still possible. An unknown address is refused with `unknown_instance`.

<!-- setup
flowkit connect reading-list robotics/reading >/dev/null
-->
<!-- run -->
```sh
flowkit disconnect robotics.reading --merge-into-parent
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
connected: false
transferred:
  to: robotics
  notes: 1
  references: 0
extension_removed: reading-list
```

## What never changes

- The text, name and place of a note or any other file that was in the folder.
- An existing `instance.yaml`, apart from a given description, and the existing state.
- The installed extension. `disconnect` does not uninstall, and `connect` does not install.
- The approval of the project and the approval of code.

Maps change in one case only: when notes are handed over between an instance and the one around it. Then their entries move from one map to the other, and references to them are rewritten.

## What is not guaranteed

- **Links to a disconnected instance are not removed.** Notes of other instances keep them, and they lead nowhere until the folder is connected again. [What does flowkit problems report?](problems.md) lists them.
- **The content is not understood.** `connect` does not look into the files that it finds. Which of them are notes, and of which type, is decided when they are registered.
- **A service goes on running.** A program that `service-enable` handed to the system is not stopped, only its next start fails. `services_left` in the answer has the command for the person who [ends it](services.md#taking-it-back).
- **Works are not closed.** Open works stay in the state of the folder; nobody sees them in lists while it is disconnected.
