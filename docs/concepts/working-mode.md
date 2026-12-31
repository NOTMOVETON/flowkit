# When is an extension used from its folder instead of being installed?

While you write or try an extension. What decides is whether the method may change under those who use it. In working mode an instance reads the extension straight from its folder every time, so an edit of an instruction or a contract takes effect with the next command, without a release. Once others rely on the method, install it: an installed version is a fixed copy that changes only when somebody releases and takes over another one.

## The difference

| | Installed | Working mode |
|---|---|---|
| You connect | `flowkit connect <id> <folder>` | `flowkit connect <path to the extension folder> <folder>` |
| `flowkit.yaml` holds | `version` and `source` | `path` |
| The files are | copied into the store of the user; the version is fixed | read where they are; no version is fixed |
| A person approves | the exact files, at `install`; other content needs a new version | the folder, once, with `approve --path`; later changes run without another question |
| Instances are shown as | `id@version` | `id@version` with the words `working folder`; the version is what the folder says now |

The fourth row is the reason to keep working mode for your own development: whoever can write into an approved folder decides what code runs.

## Trying it

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
mkdir extensions
cp -r ~/flowkit/examples/extensions/minimal extensions/naming
flowkit connect extensions/naming names --description "Как мы называем вещи"
cat flowkit.yaml
```

<!-- output -->
```
...
address: names
path: names
extension: minimal@1.0.0
reconnected: false
working: true
...
format: 2
description: Личная вики
extensions:
  minimal:
    path: extensions/naming
instances:
  - names
```

Change the description of the skill in the folder, and the next command shows it:

<!-- run -->
```sh
sed -i 's/description: Suggest a name for a thing.*/description: Предложить имя и объяснить выбор/' extensions/naming/extension.yaml
flowkit open names
```

<!-- output -->
```
...
# names

Extension: minimal@1.0.0, working folder
...
- `names.name` — Предложить имя и объяснить выбор
...
```

An edit that breaks the extension takes effect just as fast: its instances are disabled with the reason until the folder is right again, and the other instances go on. `flowkit validate <folder>` checks a folder before you rely on it.

## What it does not do

- A folder inside the project can be read right away; its operations and programs run only after `flowkit approve --path <folder>`. A folder outside the project is not even read until it is approved (`path_not_approved`).
- All instances of one extension in a project use the same files. You cannot have one instance on the installed version and another on the folder.
- The `path` in `flowkit.yaml` is relative to the project. A project that points to a folder outside itself needs that folder on the other machine too.
- A [permission to use a secret](../contracts/secret-grants.md) does not carry over between an installed version and a working folder.
- Core cannot be replaced by a folder.

The steps, including switching between the two, are in [try an extension from a folder](../scenarios/try-extension-folder.md); what installing guarantees is in [installing extensions](../contracts/installing-extensions.md).
