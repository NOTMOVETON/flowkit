# What does flowkit upgrade guarantee?

`flowkit upgrade <extension>` moves all instances of one extension in one project to another installed version, or none of them. Before it writes anything, every instance is loaded with the new version, its state is migrated and checked, and its local rules are checked. If one instance does not fit, the project stays exactly as it was. An instance that is broken stops the upgrade too, unless it belongs to another extension. Notes, maps and local rules are never changed; what a person should look at afterwards is named in the answer.

## What it moves, and to which version

| Call | Target |
|---|---|
| `flowkit upgrade <extension>` | the newest version that is installed here, but never one older than the project uses |
| `flowkit upgrade <extension> --to <version>` | exactly this installed version, newer or older |

The command installs nothing and looks for nothing on the network. [Install](installing-extensions.md) the new version first. It is a [command for a person](human-commands.md) and needs an approved project. If the project already uses the target, the command asks nothing, changes nothing and answers `status: unchanged`.

The version belongs to the project: all instances of an extension share one version, so there is no way to move only one of them. Other projects of the user keep theirs. Each project is upgraded by itself, when its owner has time for it.

An example: the instance `books` keeps a list of things to read, and its owner has replaced one text of the method. A version 1.1.0 of the extension, in which the original of this text is new, has just been installed.

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
E=~/flowkit/examples/extensions/reading-list
flowkit install $E >/dev/null
flowkit connect reading-list books >/dev/null
printf 'format: 1\nextension: reading-list\nskills:\n  read:\n    replace:\n      summary_form: {text: "Три предложения: ответ, основание, чего не хватает."}\n' > books/instance.yaml
flowkit set books queue.dds title=DDS status=waiting >/dev/null
sed -i 's/{file: instructions\/summary-form.md}/{text: "Write five sentences."}/; s/^version: 1.0.0/version: 1.1.0/' $E/extension.yaml
flowkit install $E >/dev/null
-->
<!-- run -->
```sh
flowkit upgrade reading-list
```

<!-- output -->
```
Switch the instances of an extension in this project to another version:
  project: /home/you/wiki
  from: reading-list@1.0.0
  extension: reading-list@1.1.0
  description: Keep a queue of things to read and turn each into a short summary
  digest: <digest>
  operations:
    next (operations/next.py): Return the item that is being read, or start the next waiting one, by priority and then in order
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the works and the queue

Type yes to go on: yes
extension: reading-list
from: 1.0.0
to: 1.1.0
status: upgraded
instances:
- instance: books
  migrated: false
replacements_to_review:
- instance: books
  skill: read
  assembly: summary_form
code_approved: true
```

## The order of an upgrade

1. The project is loaded with the new version. An instance whose settings or local rules do not fit it is noted as failed.
2. If the new version declares an operation `migrate`, it runs once for every instance. It receives the versions `from` and `to` and the state of the instance, and returns the parts of the state that it changes. Parts that the instance has switched off are included, because it may switch them on again.
3. The complete state of every instance is checked against the contracts of the new version, whether something was migrated or not.
4. If anything failed until here, the command ends with `upgrade_failed`. Nothing was written.
5. The changed state is written, and after it the new version with its source and digest in `flowkit.yaml`. Comments in this file stay. If one of these writes fails, all files get their old content back.
6. If the project has a [list for git](merging.md), it gets the state files of the new version. Should only this fail, the upgrade stands and the answer has `git_problem`.

During all of this the project is locked for other commands that change it; they wait. How an operation is written and what it receives is in [How do I publish a version whose state has another form?](../scenarios/migrate-state.md) `migrate` runs as code of the new version, so it needs the approval of the new version. `install` gives that; after `sync` the person runs `approve` first. The `yes` to an upgrade does not approve code: when the approval is missing, the question says so and names the command.

The old version does not have to be installed any more. The new version then reads the state by itself.

## The answer

| Field | Meaning |
|---|---|
| `extension`, `from`, `to` | which extension moved and between which versions |
| `status` | `upgraded` or `unchanged`; the fields below exist only after `upgraded` |
| `instances` | every instance that moved. `migrated` tells whether `migrate` ran for it, `result` is what it answered |
| `replacements_to_review` | texts of the method that this instance replaces and whose original is another one now |
| `layout_changes` | folders that the extension proposes and that changed: path and new description, or `null` for one it no longer proposes. Absent if there are none |
| `code_approved` | whether agents may run the operations of the new version |
| `approve` | the command with which a person approves them; absent if they are approved |
| `gitattributes_updated` | `true` when the list for git in `.gitattributes` changed; commit that file too |
| `git_problem` | why the list for git could not be renewed; absent if nothing went wrong |

A replacement keeps working after an upgrade, because the instance decides which text is used. But it was written with the old original in view. For each line of `replacements_to_review` compare the new original with the replacement and decide which of them should stay. If the old version is no longer installed, there is nothing to compare with, and the list is empty; that does not mean that all replacements still fit.

`layout_changes` is only a report. No folder is created, renamed or described in the map of an existing instance.

## What does not fit

The next version of the extension has renamed the text that `books` replaces. The replacement would have no effect any more, so the instance cannot be loaded with this version:

<!-- setup
E=~/flowkit/examples/extensions/reading-list
sed -i 's/summary_form/summary_shape/g; s/^version: 1.1.0/version: 2.0.0/' $E/extension.yaml
flowkit install $E >/dev/null
-->
<!-- run: fails -->
```sh
flowkit upgrade reading-list
```

<!-- output -->
```
error:
  code: upgrade_failed
  message: 'Nothing was changed. books cannot move to reading-list@2.0.0: Skill read does not use an assembly ''summary_form''.'
  details:
    extension: reading-list
    to: 2.0.0
    instances:
    - instance: books
      problem:
        code: invalid_replacement
        message: Skill read does not use an assembly 'summary_form'.
        details:
          field: skills read replace
          assembly: summary_form
          used:
          - core.framing
          - core.write_note
          - read
          - summary_shape
...
```

`details.instances` names every instance that cannot move, not only the first, each with its own error. Frequent ones are:

| Code of the problem | What to do |
|---|---|
| `invalid_replacement`, `unknown_setting`, `invalid_use` | change or remove the local rule in `instance.yaml` |
| `schema_validation` | the state or a setting does not fit the contract of the new version: correct it with `set` or `settings`, or ask the author for a migration |
| `code_not_approved` | approve the new version |
| an error of the handler, such as `handler_timeout` | the migration itself failed; its author has to correct it |

An instance that was [broken](broken-instances.md) before stops the upgrade as well if it is still broken with the new version. Broken instances of other extensions do not matter.

Sometimes FlowKit cannot tell which extension a broken instance belongs to, because its folder is gone or its `instance.yaml` is no YAML or names none. It may be one of those that have to move, so it stops the upgrade too, and the message says that this is not known. Repair such an instance or disconnect it, then repeat the upgrade. If `instance.yaml` still names its extension, as with a misspelt field, that decides.

The project works on with the old version. The upgrade may be repeated as often as needed: until it succeeds, it leaves nothing that a next attempt would find.

## Other refusals

These come before any instance is looked at, and nothing changes:

| Code | Condition |
|---|---|
| `extension_not_declared` | the project does not use this extension |
| `extension_not_installed` | the version after `--to` is not installed here |
| `invalid_version` | `--to` is not a version such as `1.2.0` |
| `invalid_request` | the project uses the extension from [its folder](../concepts/working-mode.md), which has no fixed version |
| `project_not_approved` | the project has no approval |
| `not_confirmed` | the person did not type `yes` |

<!-- run: fails -->
```sh
flowkit upgrade reading-list --to 3.0.0
```

<!-- output -->
```
error:
  code: extension_not_installed
  message: 'reading-list@3.0.0 is not installed. A person can run: flowkit install <source>, where the source is its folder or git+<url>.'
...
```

## Going back

`--to` with an older installed version goes the same way back, with the same checks:

<!-- run -->
```sh
flowkit upgrade reading-list --to 1.0.0 | tail -12
```

<!-- output -->
```
extension: reading-list
from: 1.1.0
to: 1.0.0
status: upgraded
...
```

This is another upgrade and not an undo. The `migrate` of the older version runs, if it has one, and that version cannot know a form of state that came later. If the state does not fit the old contracts, the command refuses. A project under git also has the way back that git gives: `flowkit.yaml` and the state of an instance are ordinary files in it.

## What is not guaranteed

- **Notes are not migrated.** An upgrade never changes a note or a map. If a new version no longer defines a type that a note has, the note keeps it in the map, and so does a link whose relation is gone. `upgrade` does not say so; [`flowkit problems`](problems.md) lists them afterwards as `unknown_types` and `unfit_links`.
- **Closed works are not migrated.** `migrate` gets the state, not the archive. Closed works keep the fields that they had.
- **A state file of a part that the new version dropped stays** in the folder of the state. FlowKit does not read it and does not delete it.
- **A migration can be wrong.** FlowKit checks that its result fits the contract, not that it means the same.
- **Texts that a session already has stay as they are.** A running session works by the new instructions after it has opened the skill again.
