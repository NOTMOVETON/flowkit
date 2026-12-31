# How do I start a project?

You run `flowkit init` in the folder of the project, in your own terminal, and then connect one instance for each thing you want to keep notes or works about. `init` creates `flowkit.yaml` and approves the project on this machine; `connect` creates or takes a folder and never moves or overwrites what is already in it. With Core, which is always there, two commands give you a working wiki.

You are the owner of the project. You want a wiki with a section on robotics that agents can read and write. The program is [installed](install-program.md), and `~/wiki` does not exist yet.

## Create the project

In your terminal:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики" --agents-file
```

The command shows what it is about to do and goes on only when you type `yes`:

<!-- output -->
```
Create a FlowKit project and let agents read its texts:
  project: /home/you/wiki
  description: Личная вики
  git: FlowKit will merge its own files: .gitattributes and the local git configuration name its driver
  rules files: a line about FlowKit is added to AGENTS.md

Type yes to go on: yes
root: /home/you/wiki
approved: true
gitignore_updated: true
git:
  merge_driver: flowkit merge-file -- %O %A %B %P
  attributes: /home/you/wiki/.gitattributes
agents_files_updated:
- AGENTS.md
```

What has happened:

- `flowkit.yaml` is the file that makes this folder a project. It holds the description now, and the instances and extensions later: [What may stand in flowkit.yaml](../contracts/flowkit-yaml.md).
- The project is approved for you on this machine. The approval is not written into the project: [What must a person approve](../contracts/approvals.md).
- In a git repository, `.flowkit/` (the local data of this machine) went into `.gitignore`, and git was told to merge the files of FlowKit by record and field: [merging](../contracts/merging.md).
- `--agents-file` added to `AGENTS.md` the line that leads an agent without a plugin to FlowKit. Leave the option out when every agent you use has the plugin: [working without a plugin](work-without-plugin.md).

`--description` is optional. It is one line that agents see when they open the project.

## Connect the first instances

An instance is a folder of the project to which one extension applies, with its own notes, map, state and local rules. Core is an extension too, and it is enough for notes and works.

<!-- run -->
```sh
flowkit connect core . --name wiki --description "Общие заметки"
flowkit connect core robotics --description "Робототехника"
```

<!-- output -->
```
address: wiki
path: .
extension: core@1.0.0
reconnected: false
initialize: wiki.initialize
address: robotics
path: robotics
extension: core@1.0.0
reconnected: false
initialize: robotics.initialize
```

The first command made the root folder an instance. It has no folder name of its own, so `--name` gives it one; without `--name` it would be called after its extension, `core`. The second created `robotics/` with `instance.yaml`, `map.yaml` and the folder `state/`. `initialize` names the skill with which an agent gets to know a new instance.

You do not have to connect the root. A project may have instances only in folders, and a folder needs to be an instance only when it needs its own rules, state or method: [when a folder becomes an instance](../concepts/nested-instance.md). `connect` changes files that an agent may also change after you agreed, so you can ask an agent to run it.

## Check the result

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
root: /home/you/wiki
approved: true
description: Личная вики
core: core@1.0.0
instances:
- address: wiki
  path: .
  extension: core@1.0.0
  description: Общие заметки
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Робототехника
broken: []
extensions: []
counts:
  instances: 2
  broken: 0
  notices: 0
```

The goal is reached when `approved` is `true`, every folder you connected stands under `instances`, and `broken` is empty. `extensions` lists what you installed and use; Core is not listed there.

Now start an agent in `~/wiki`. With a plugin the session begins with the entry of the project, which lists `wiki` and `robotics`; without one the agent runs `flowkit open` itself. From there on you ask for things in your own words: [How does a session go](work-session.md).

## A folder that already has your files

Often the notes exist before the instance does. Put FlowKit on top of them:

<!-- run -->
```sh
mkdir old-notes && printf '# DDS\n\nDDS передаёт сообщения без брокера.\n' > old-notes/dds.md
flowkit connect core old-notes --description "Старые заметки"
```

<!-- output -->
```
address: old-notes
path: old-notes
extension: core@1.0.0
reconnected: false
initialize: old-notes.initialize
notices:
- code: existing_content
  message: The folder already had files. Nothing was moved; describe its folders and notes in the map.
```

The files stay where they are, byte for byte. None of them is a note yet, because a note is a file that the map knows:

<!-- run -->
```sh
flowkit problems old-notes
```

<!-- output -->
```
instances:
- instance: old-notes
  unregistered:
  - dds.md
```

To finish, tell the agent "get to know old-notes". It opens the skill named under `initialize`, describes the folders and registers the notes: [bringing existing notes into an instance](import-notes.md). Until then the files can be read and edited as before, but search does not find them.

Two more notices can come with `connect`: `existing_place` when folders named `state` or `archive` were already there and now also hold FlowKit's files (set other `places` in [instance.yaml](../contracts/instance-yaml.md)), and `code_not_approved` when the code of the extension still [needs your approval](../contracts/approvals.md).

## What can go wrong

An agent cannot create a project for you. `init` run by an agent, or with its input or output piped, is refused and nothing is written:

```
error:
  code: human_required
  message: 'Only a person can run init, in an interactive terminal: flowkit init --description ''Личная вики'''
  details:
    command: init
```

An answer other than `yes` to the question ends with `not_confirmed`, again without any change.

In a folder that is a project already, `init` asks its question and then refuses:

<!-- run: fails -->
```sh
flowkit init
```

<!-- output -->
```
error:
  code: already_initialized
  message: 'flowkit.yaml already exists here. To approve it, run: flowkit allow'
...
```

`init` works on the current folder and does not look upwards, so in a subfolder of a project it creates a second project inside the first. The two do not see each other's notes: [what the border of a project decides](../concepts/project.md). Run it in the root.

A folder is connected once:

<!-- run: fails -->
```sh
flowkit connect core robotics
```

<!-- output -->
```
error:
  code: already_connected
  message: robotics is already connected.
  details:
    path: robotics
```

The other refusals of `connect` leave everything unchanged as well; [what connect changes](../contracts/connecting.md) lists them. To use a method of your own or somebody else's in a folder, [install its extension first](connect-extension.md). Outside a git repository `init` skips the two git steps. If you run `git init` later, run `flowkit setup-git` once and add the line `.flowkit/` to `.gitignore` yourself, because `setup-git` does not. Arguments of the commands: [`init`](../reference/commands/project.md#init), [`connect`](../reference/commands/extensions.md#connect).
