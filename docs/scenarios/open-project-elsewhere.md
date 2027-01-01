# How do I use a project that came from another machine?

A clone, a new git worktree or a copied folder brings the notes, the maps, the state and the rules, and nothing you allowed. Look at the project, run `flowkit allow` in its folder, then `flowkit sync` to install its extensions, `flowkit approve <id>` for each extension with code, and `flowkit setup-git` in a fresh clone. Until `allow`, agents get nothing from the project.

You are the owner. Your wiki lies in a git repository. It has an instance `robotics` of Core and an instance `robotics.reading` of the extension `reading-list`. The project keeps that extension in its own folder `extensions/reading-list` and installed it by this relative path, so the source travels with the repository. You clone it on a machine where FlowKit is [installed](install-program.md) and nothing of this project was ever allowed. The example uses a local clone on a machine without the extension, which behaves the same way.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir extensions && cp -r ~/flowkit/examples/extensions/reading-list extensions/
flowkit install extensions/reading-list
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
printf '# DDS\n' > robotics/dds.md
flowkit register robotics dds.md
flowkit setup-git
git add -A && git commit -qm wiki
flowkit uninstall reading-list
cd ~
-->

## What travelled and what did not

| In git, so it arrives | Of the other machine, so it does not |
|---|---|
| `flowkit.yaml`, with each extension's version and source | the approval of the project |
| notes, `map.yaml`, `instance.yaml`, `state/`, `archive/` | installed extensions and the approval of their code |
| local rules and `.gitattributes` | [secrets](../concepts/secret.md) (`.secrets/` is ignored by git) and the permissions to use them |
| | your user settings, the search model, the git configuration of the merge driver |
| | `.flowkit/`: what sessions received, copies for `revert`, the search index |

The full layout: [which folders and files FlowKit uses](../contracts/folders-and-files.md).

## Look first

<!-- run -->
```sh
git clone -q ~/wiki ~/wiki-copy && cd ~/wiki-copy
flowkit status
```

<!-- output -->
```
root: /home/you/wiki-copy
approved: false
hint: 'A person must review this project and run: flowkit allow'
```

`status` of a project that is not approved says only that. An agent that asks for more is refused:

<!-- run: fails -->
```sh
flowkit open
```

<!-- output -->
```
error:
  code: project_not_approved
  message: 'A person must review this project and run: flowkit allow'
  details:
    root: /home/you/wiki-copy
```

Approval means that you let agents read the texts of this folder and follow them: rules, notes, instructions of extensions it points to. Read what came before you allow it, above all `flowkit.yaml`, the files named `instance.yaml` and the rules they name.

## Allow the project

<!-- run -->
```sh
flowkit allow
flowkit status
```

The question lists the instances and where each extension comes from:

<!-- output -->
```
Let agents read the texts of this project:
  project: /home/you/wiki-copy
  description: Личная вики
  instances:
    robotics (robotics), core@1.0.0
    robotics.reading (robotics/reading), reading-list
  extensions:
    reading-list@1.0.0 from extensions/reading-list

Type yes to go on: yes
...
broken:
- address: robotics.reading
  path: robotics/reading
  extension: reading-list
  reason:
    code: extension_not_installed
    message: 'reading-list@1.0.0 is not installed on this machine. A person can run: flowkit sync'
...
git_hint: '.gitattributes asks for the merge driver of FlowKit, but git does not know it on this machine, so maps and state would be merged line by line. Run: flowkit setup-git'
...
```

`robotics` works already. `robotics.reading` is switched off alone until its extension is there.

## Install and approve the extensions

`sync` installs what `flowkit.yaml` names and the machine does not have, from the recorded sources:

<!-- run -->
```sh
flowkit sync
```

<!-- output -->
```
Install the extensions of this project where they are missing; their code stays unapproved:
  project: /home/you/wiki-copy
  extensions:
    reading-list@1.0.0 from extensions/reading-list

Type yes to go on: yes
extensions:
- id: reading-list
  status: installed
  version: 1.0.0
  code_approved: false
```

Installing is not approving. The instance now opens, but the operations of the extension do not run and its programs do not start:

<!-- run: fails -->
```sh
flowkit call robotics.reading next --request-id first
```

<!-- output -->
```
error:
  code: code_not_approved
  message: 'The code of reading-list@1.0.0 is not approved on this machine. A person must review it and run: flowkit approve reading-list@1.0.0'
...
```

`approve` shows every operation and program with the secrets it asks for. After it, set up git:

<!-- run -->
```sh
flowkit approve reading-list
flowkit setup-git
flowkit status
git status --short
```

<!-- output -->
```
Let agents run these operations as programs on this computer:
  extension: reading-list@1.0.0
...
  operations:
    next (operations/next.py): Return the item that is being read, or start the next waiting one, by priority and then in order
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the works and the queue

Type yes to go on: yes
...
instances:
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Робототехника
- address: robotics.reading
  path: robotics/reading
  extension: reading-list@1.0.0
  description: Что прочитать по робототехнике
broken: []
extensions:
- id: reading-list
  version: 1.0.0
  source: extensions/reading-list
  code_approved: true
...
```

The goal is reached: `broken` is empty, every extension has `code_approved: true`, `git_hint` is gone, and `git status` prints nothing, because nothing of this changed the files of the project. If an extension needs secrets, `status` also lists them under `secrets` with the command for each: [giving a key to an extension](give-secret.md). For search by meaning the model has to be downloaded on this machine too: [switching it on](search-by-meaning.md).

## A git worktree

A worktree shares the git configuration of its repository, so the merge driver is known there. The approval is of a folder, so it is asked again:

<!-- run -->
```sh
git worktree add -q ~/wiki-tree -b try && cd ~/wiki-tree
flowkit status
git config --get merge.flowkit.driver | cut -d';' -f1
```

<!-- output -->
```
root: /home/you/wiki-tree
approved: false
hint: 'A person must review this project and run: flowkit allow'
o=$(flowkit merge-file -- %O %A %B %P 2>&1)
```

The same holds when you move or re-create a project folder: the approval belongs to this very folder. Changes that arrive later with `git pull` need no new `allow`. A change that brings another extension version shows up as `extension_not_installed`, and `flowkit sync` installs it. An extension that the project reads [from a folder](try-extension-folder.md) runs what the pull brought without a new question once you approved that folder.

## When sync cannot find the source

If an extension was installed from a folder that was not named relative to the project, `flowkit.yaml` records an absolute path, and that path exists only where it was installed:

```yaml
extensions:
  reading-list:
    version: 1.0.0
    source: /home/anna/reading-list
```

On another machine `sync` then fails:

```
error:
  code: sync_failed
  message: 'Could not restore: reading-list. The project names a folder that exists only on one machine for reading-list (/home/anna/reading-list), so sync cannot install it elsewhere. In flowkit.yaml write the folder relative to the project, or a git+<url>.'
  details:
    extensions:
    - id: reading-list
      status: failed
      problem:
        code: source_failed
        message: No extension folder at /home/anna/reading-list.
        details:
          source: /home/anna/reading-list
```

Nothing else is lost: the other extensions of the list are restored all the same, and the instances of this one stay switched off with their files untouched. Edit `source` in `flowkit.yaml` to an address that this machine can reach, such as `git+https://…#folder` or a path relative to the project, and run `flowkit sync` again. The version stays; a source that gives another one, or other files than the project recorded, is refused with `source_mismatch`. On the machine where the project was made, `flowkit status` warns about such a path under `source_hint`, so correct it there before you share the project.

Arguments: [`allow`](../reference/commands/project.md#allow), [`sync`](../reference/commands/project.md#sync), [`approve`](../reference/commands/extensions.md#approve), [`setup-git`](../reference/commands/state.md#setup-git).
