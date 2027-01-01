# How do I install an extension and connect it to a folder?

Two steps: `flowkit install <source>` in your terminal copies the extension to your machine, once for all your projects and with your approval of its code; then `flowkit connect <id> <folder>` applies it to a folder of one project. Installing changes no project, and connecting can be left to an agent.

You are the owner. Your project has an instance `robotics`, and you want a queue of things to read inside it. The extension that keeps such a queue is the example `reading-list`, which lies in the FlowKit repository cloned to `~/flowkit`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
-->

## See what is there

<!-- run -->
```sh
cd ~/wiki
flowkit extensions
```

<!-- output -->
```
core: core@1.0.0
installed: []
available:
- extension: authoring@1.0.0
  description: Make FlowKit extensions out of a practice, existing instructions or a third-party skill
  install: flowkit install bundled:authoring
project: []
```

`core` is always there. `installed` is what you have on this machine, `available` what comes with FlowKit and is not installed yet, `project` what this project uses. Connecting something that is not installed changes nothing:

<!-- run: fails -->
```sh
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
```

<!-- output -->
```
error:
  code: extension_not_installed
  message: 'reading-list is not installed. A person can run: flowkit install <source>, where the source is its folder or git+<url>.'
  details:
    extension: reading-list
    command: flowkit install <source>
    installed: []
```

An agent that meets this error tells you the command and waits.

## Install it

The source is one of three:

| Source | Meaning |
|---|---|
| a folder, such as `~/flowkit/examples/extensions/reading-list` | the files of that folder, copied now |
| `git+<url>[@ref][#folder]` | a repository at a branch or tag, or a folder of it |
| `bundled:<id>` | an extension that comes with FlowKit |

<!-- run -->
```sh
flowkit install ~/flowkit/examples/extensions/reading-list
```

<!-- output -->
```
Install this extension for all your projects and let agents run its operations as programs on this computer:
  extension: reading-list@1.0.0
  description: Keep a queue of things to read and turn each into a short summary
  source: /home/you/flowkit/examples/extensions/reading-list
  digest: <digest>
  operations:
    next (operations/next.py): Return the item that is being read, or start the next waiting one, by priority and then in order
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the works and the queue

Type yes to go on: yes
extension: reading-list@1.0.0
description: Keep a queue of things to read and turn each into a short summary
status: installed
...
```

Read the question before you answer. Operations and programs are code that runs on your computer with your rights; an extension without code shows `none` there, and its texts are still instructions that agents will follow. The digest is of exactly the files that will be installed. FlowKit keeps its own copy, so later edits of the source folder change nothing until you install again.

## Connect it

<!-- run -->
```sh
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
```

<!-- output -->
```
address: robotics.reading
path: robotics/reading
extension: reading-list@1.0.0
reconnected: false
initialize: robotics.reading.initialize
```

The folder now holds what the instance owns, and the extension's layout stands in the new map as folder descriptions:

<!-- run -->
```sh
ls robotics/reading
cat robotics/reading/map.yaml
cat flowkit.yaml
```

<!-- output -->
```
instance.yaml
map.yaml
state
format: 1
folders:
  sources:
    about: Texts that were read, one note for each
  summaries:
    about: Summaries, one for each source and question
files: {}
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
```

The address is `robotics.reading` because the folder lies inside the instance `robotics`: [what a nested instance is](../concepts/nested-instance.md). `--name` gives another last part.

`initialize` names the skill that gets to know the new instance. Tell an agent "get to know robotics.reading", or open the address yourself to see its text. Extensions without such a skill answer with `ext:core.initialize` and an `initialize_from`.

## Check the result

<!-- run -->
```sh
flowkit extensions
```

<!-- output -->
```
core: core@1.0.0
installed:
- extension: reading-list@1.0.0
  source: /home/you/flowkit/examples/extensions/reading-list
  description: Keep a queue of things to read and turn each into a short summary
  skills:
  - frame
  - read
  - initialize
  code_approved: true
...
project:
- id: reading-list
  version: 1.0.0
  source: /home/you/flowkit/examples/extensions/reading-list
  code_approved: true
  portable: false
```

The goal is reached when `project` lists the extension with `code_approved: true`, and `flowkit status` lists `robotics.reading` with an empty `broken`.

`portable: false` means that `flowkit.yaml` names a folder that exists only on your machine, and `status` adds a `source_hint`. A folder is recorded relative to the project when it lies inside the project or when you gave it to `install` as a relative path; otherwise it is recorded as an absolute path. Before you share the project, install from git or keep the extension inside the project: [moving to another machine](open-project-elsewhere.md).

## One version for the whole project

`flowkit.yaml` holds one version of each extension. The same extension can be connected to many folders, and all of them use that version. Installing a newer version on your machine switches no project: [upgrading](upgrade-extension.md). Two versions of an extension can be installed side by side for two projects.

An installed version never changes under you. Installing other files with the same version number is refused:

<!-- run: fails -->
```sh
cp -r ~/flowkit/examples/extensions/reading-list ~/reading-list
sed -i 's/^description: .*/description: Another text/' ~/reading-list/extension.yaml
flowkit install ~/reading-list
```

<!-- output -->
```
error:
  code: version_conflict
  message: reading-list@1.0.0 is already installed with other content. Publish a new version or uninstall it first.
...
```

Give the changed extension a new number. Installing exactly the same files again answers `status: unchanged` and repairs a damaged copy.

## Uninstall

`uninstall` removes a version for every project of this machine. It does not ask which projects use it:

<!-- run -->
```sh
flowkit uninstall reading-list
flowkit status
```

<!-- output -->
```
Remove this extension for all your projects; those that use it will report it as missing:
  extension: reading-list@1.0.0
  source: /home/you/flowkit/examples/extensions/reading-list

Type yes to go on: yes
extension: reading-list@1.0.0
installed: false
...
broken:
- address: robotics.reading
  path: robotics/reading
  extension: reading-list
  reason:
    code: extension_not_installed
    message: 'reading-list@1.0.0 is not installed on this machine. A person can run: flowkit sync'
...
```

Nothing in the folder is touched: notes, map, state and rules stay, and only this instance is switched off. `robotics` goes on working. Installing the version again, or `flowkit sync`, which takes the recorded source, brings the instance back. When several versions are installed, name one: `flowkit uninstall reading-list@1.0.0`.

To remove the instance from the project instead, [disconnect it](disconnect-instance.md). To work with an extension that you are still writing, [connect its folder](try-extension-folder.md) without installing. What exactly `install` and `connect` check, write and refuse: [installing extensions](../contracts/installing-extensions.md) and [connecting](../contracts/connecting.md). Arguments: [`install`](../reference/commands/extensions.md#install), [`connect`](../reference/commands/extensions.md#connect), [`extensions`](../reference/commands/extensions.md#extensions).
