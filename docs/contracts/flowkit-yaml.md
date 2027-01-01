# What may stand in flowkit.yaml?

`flowkit.yaml` makes its folder a project. It says what the project is, which extensions it uses and in which version, and which folders are its instances. Only `format: 2` is required, and six fields exist; every other field is refused. A mistake in this file stops every command that needs the project, because without it FlowKit does not know what the project consists of.

[`flowkit init`](../reference/commands/project.md#init) creates the file. [`connect`, `disconnect`](connecting.md) and [`upgrade`](upgrading-extensions.md) change it and keep your comments. You may also edit it by hand: the next command reads it as it is then. How FlowKit reads YAML, and what happens to comments, is described in [How does FlowKit read and write its YAML files](yaml-files.md).

## A complete example

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
flowkit install ../flowkit/examples/extensions/reading-list
mkdir -p extensions rules robotics/arm robotics/reading naming
cp -r ~/flowkit/examples/extensions/minimal extensions/
echo "Отвечай по-русски." > rules/project.md
printf 'format: 1\nextension: core\n' > robotics/instance.yaml
cp robotics/instance.yaml robotics/arm/
printf 'format: 1\nextension: reading-list\n' > robotics/reading/instance.yaml
printf 'format: 1\nextension: minimal\n' > naming/instance.yaml
-->
<!-- file: flowkit.yaml -->
```yaml
format: 2
description: Личная вики о роботах             # shown in the project entry
instructions: {file: rules/project.md}         # for every session of the project

extensions:                                    # every extension used here, except Core
  reading-list:
    version: 1.0.0                             # an installed version
    source: ../flowkit/examples/extensions/reading-list
  minimal:
    path: extensions/minimal                   # working mode: read from this folder

instances:                                     # folders, in the order of the lists
  - robotics
  - {path: robotics/arm, name: manipulator}    # another name than the folder has
  - robotics/reading
  - naming

search:
  semantic: off                                # search by words only
  external: false                              # never send texts of this project anywhere
```
<!-- run -->
```sh
flowkit status
```
<!-- output -->
```
root: /home/you/wiki
approved: true
description: Личная вики о роботах
core: core@1.0.0
instances:
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Notes in robotics
- address: robotics.manipulator
  path: robotics/arm
  extension: core@1.0.0
  description: Notes in robotics/arm
- address: robotics.reading
  path: robotics/reading
  extension: reading-list@1.0.0
  description: Keep a queue of things to read and turn each into a short summary
- address: naming
  path: naming
  extension: minimal@1.0.0
  description: Name things so that a newcomer understands them
  working: true
broken: []
extensions:
- id: reading-list
  version: 1.0.0
  source: ../flowkit/examples/extensions/reading-list
  code_approved: true
- id: minimal
  working: true
  path: extensions/minimal
  version: 1.0.0
  code_approved: true
...
```

## The fields

| Field | Value | Default | Meaning |
|---|---|---|---|
| `format` | the number `2`, required | | Version of the format of this file. `"2"` in quotes is a text and is refused |
| `description` | text that is not blank | none | What the project is. Stands in the project entry and in `status` |
| `instructions` | [text or file](yaml-files.md) | none | Rules for every session of the project, given in the project entry after the general rules of FlowKit |
| `extensions` | mapping: id of an extension to its declaration | empty | Which files the project uses for each extension |
| `instances` | list of folders | empty | The connected instances |
| `search` | mapping | empty | How this project may be searched |

`extensions`, `instances` and `search` may be there without a value, which means empty. `description:` and `instructions:` with nothing behind them are refused. The order of the fields does not matter.

## `description` and `instructions`

`description` is one text; keep it to a line. `instructions` are the place for rules that hold in every instance, such as the language of the answers. What applies to one instance belongs into `rules` of its [`instance.yaml`](instance-yaml.md).

The path of a file starts at the root of the project. FlowKit checks it when the text is needed and not when `flowkit.yaml` is read. If the file is missing, `status` still works, but every `open` ends with an error, also that of an instance or a skill, because the project entry belongs to all of them:

<!-- run: fails -->
```sh
mv rules/project.md rules/common.md
flowkit open robotics
```
<!-- output -->
```
error:
  code: missing_file
  message: instructions names rules/project.md, which does not exist
  details:
    path: /home/you/wiki/rules/project.md
    field: instructions
```
<!-- setup
mv rules/common.md rules/project.md
-->

A file outside the project gives `path_not_approved` until a person allows it with [`allow-path`](../reference/commands/project.md#allow-path).

## `extensions`

The key is the id of the extension. The value has one of two forms, and mixing them is refused with `invalid_fields`.

**An installed version:**

| Field | Value | Meaning |
|---|---|---|
| `version` | exactly `X.Y.Z`, required | The version from the store of this machine. Numbers without leading zeros; no ranges and no `latest` |
| `source` | text | Where [`flowkit sync`](../reference/commands/project.md#sync) gets this version on a machine that does not have it |
| `digest` | text | Digest of the files of this version. `sync` refuses other files under the same version. Without it nothing is compared. An extension with the source `bundled` has none, because its files come with FlowKit itself |

**A working folder**, which is [working mode](../concepts/working-mode.md):

| Field | Value | Meaning |
|---|---|---|
| `path` | path, relative to the root of the project or absolute | The extension is read from this folder as it is at any moment. It has no fixed version |

All instances of an extension in a project share this one declaration, so they always have the same version. `core` never stands here: the Core that comes with the program is always used, and an entry for it is refused with `invalid_project`. An extension may be declared without an instance; then the declaration fixes which version a [one-off call](../scenarios/use-method-once.md) uses.

The declaration does not install anything and does not approve anything. An extension that is declared but not installed breaks only the instances that use it, with `extension_not_installed`. The id in the manifest of a working folder has to be the key, or the instances break with `extension_mismatch`.

### `source`

| Source | Example | On another machine |
|---|---|---|
| `git+<url>[@<ref>][#<folder>]` | `git+https://example.org/methods.git@v1.0.0#reading-list` | works where the address can be reached. Schemes: `https`, `http`, `ssh`, `git`, `file` |
| `bundled` | `bundled` | works with a FlowKit that comes with this extension |
| folder relative to the project | `../methods/reading-list` | works if the folder is there too, for example as a checkout beside the project |
| absolute folder | `/home/you/methods/reading-list` | does not work |

`connect` and `upgrade` write the source and the digest for you, for `bundled` only the source. They write a folder relative to the project when it lies inside the project, or when the person who installed the extension named it by a relative path; any other folder stays absolute. The text of a source is not checked when the file is read, only when it is used: a wrong one shows up as `source_failed` or `unsupported_source` in the answer of `sync`. What `sync` does with it is described in [What is guaranteed when an extension is installed](installing-extensions.md).

A declaration without `source` is allowed. On a machine that has the version nothing changes. Elsewhere `sync` cannot get it and a person has to install it by hand.

### An absolute path is reported

An absolute `source` or `path` holds on one machine only. `status` marks such an extension with `portable: false` and explains it in `source_hint`:

<!-- run -->
```sh
sed -i "s|source: \.\./|source: $HOME/|" flowkit.yaml
flowkit status
```
<!-- output -->
```
...
extensions:
- id: reading-list
  version: 1.0.0
  source: /home/you/flowkit/examples/extensions/reading-list
  code_approved: true
  portable: false
...
source_hint: The project names a folder that exists only on one machine for reading-list (/home/you/flowkit/examples/extensions/reading-list), so sync cannot install it elsewhere. In flowkit.yaml write the folder relative to the project, or a git+<url>.
...
```

This is a hint and no error: on this machine everything goes on. `sync` gives the same hint, and names the folder again in its error `sync_failed` when it cannot restore an extension.

## `instances`

Each entry is the path of a folder, relative to the root of the project, or a mapping:

| Field | Value | Meaning |
|---|---|---|
| `path` | path inside the project, required | Folder of the instance; `.` is the root of the project itself |
| `name` | name | The name of the instance in its address. Without it the last part of the path counts, and for `.` the id of the extension |

The names of the connected folders around an instance and its own name make its address. The rules, with examples, are in [How are instances and notes named](addresses.md). The order of the list is the order in which the project entry and `status` show the instances; it has no other effect, so an inner instance may stand before the outer one.

A folder counts as an instance only because it is listed here. An `instance.yaml` in a folder that is not listed has no effect, and a listed folder without `instance.yaml` is a [broken instance](broken-instances.md). To connect a new folder use `connect`: it writes both files and checks them together.

## `search`

Three fields. They are a narrower version of the settings of the user, see [What may stand in config.yaml of a user](config-yaml.md):

| Field | Value | Meaning |
|---|---|---|
| `semantic` | `off`, `local`, `http` | How to search by meaning in this project, instead of the choice of the user |
| `model` | name of a [local model](search-models.md) | Which model `local` uses here. An unknown name is not refused here; `search` then says `unknown_model` and goes on by words |
| `external` | only `false` | Texts of this project never go to an external service, whatever the user allowed |

A project may restrict and cannot permit. It may not say `external: true`, and it may not name the address of a service, a key or the number of threads, because all of these belong to the user whose machine it is. Otherwise a cloned repository could send your notes to an address of its choice.

## What is refused

| Mistake | Code |
|---|---|
| `format` is missing or not the number 2 | `invalid_project` |
| Unknown field, also inside a declaration, an entry of `instances` or `instructions`; `version` or `path` missing | `invalid_fields` |
| `core` under `extensions`; the same folder twice (`a` and `a/` are the same); two instances with the same address | `invalid_project` |
| `version` that is not `X.Y.Z` | `invalid_version` |
| Id of an extension or name of an instance that breaks the rule for names, also a folder such as `my notes` without `name` | `invalid_name` |
| Folder of an instance that is absolute, contains `..`, or has `.git`, `.flowkit` or `.secrets` in its path | `invalid_path` |
| Blank `description`, `instructions`, `source`, `digest` or `path`; a list or mapping of the wrong kind | `invalid_value` |
| Anything not listed above under `search` | `schema_validation` |
| `flowkit.yaml` is a symbolic link or has a second hard link | `invalid_project` |

The first mistake that is found is reported, and the command changes nothing. A name that does not fit comes with one that does:

<!-- file: flowkit.yaml -->
```yaml
format: 2
instances:
  - robotics
  - мои заметки
```
<!-- run: fails -->
```sh
flowkit status
```
<!-- output -->
```
error:
  code: invalid_name
  message: Use letters, digits, '_' and '-' for name of instance мои заметки (choose one with name:), not 'мои заметки'; 'мои-заметки' would do.
  details:
    field: name of instance мои заметки (choose one with name:)
    suggestion: мои-заметки
```

`- {path: мои заметки, name: заметки}` is right: the folder keeps its name, and the address gets another one.

And a project that tries to permit what only the user may:

<!-- file: flowkit.yaml -->
```yaml
format: 2
search: {external: true}
```
<!-- run: fails -->
```sh
flowkit status
```
<!-- output -->
```
error:
  code: schema_validation
  message: 'search/external: False was expected'
  details:
    label: search
    pointer: /external
    constraint: const
```

## What this file does not hold

The approval of the project and of code is kept [on each machine](approvals.md), not here: whoever clones the project has to approve it. Settings and local rules of an instance stand in its `instance.yaml`, descriptions of folders and notes in its [`map.yaml`](map-yaml.md). After an edit by hand, `flowkit status` shows whether the file can be read, and under `broken` which instances cannot be used.
