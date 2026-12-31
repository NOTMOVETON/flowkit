# What must a person approve, and how long does it hold?

A person approves six things, each for itself: that agents read a project, that the code of an extension runs, that a project uses a path outside its folder, that code gets a secret, that the text of notes goes to an external service, and that a program is kept running. An approval holds for one user on one machine until the person withdraws it or the approved thing becomes another one. It never lies in the project, so a project cannot bring its own approvals with it.

## The six approvals

| What is approved | Given with | Withdrawn with | Ends by itself when |
|---|---|---|---|
| Agents get the texts of a project | `init`, `allow` | `revoke` | the project is another folder: copied, cloned, or moved |
| The code of an installed extension runs | `install`, `approve <extension>` | `unapprove <extension>`, `uninstall` | any installed file differs from what was approved |
| The code of a working folder runs | `approve --path <folder>` | `unapprove --path <folder>` | another folder stands at the path; edits do not end it |
| A project uses a file or folder outside itself | `allow-path` | `revoke-path` | the project or the outside folder is another one |
| The code of an extension gets a secret | `allow-secret` | `revoke-secret` | see [How long does the permission to use a secret hold?](secret-grants.md) |
| Search sends the text of notes to an external service | `config search.external true` | `config search.external false` | never; see [When may the text of a note leave the machine?](note-texts-leaving.md) |
| A program runs without a person starting it | `service-enable` | `service-disable` | see [What happens when a program is handed to the service manager?](services.md) |

The code of an extension has two rows because an installed extension and a working folder are recognised in different ways. All commands in the table are [commands for a person](human-commands.md): an agent can name the command, but its call is refused.

One approval does not include another. An approved project may use an extension whose code is not approved: its skills can be opened, its operations do not run. Approved code gets no secret until the secret is allowed too. And `install` approves the code for all projects of the user, but opens none of these projects to agents.

## The project

`flowkit init` creates a project and approves it. A project that came from somewhere else is approved with `flowkit allow`, which shows its description, instances and extensions before it asks.

What is approved is this folder, not its content. FlowKit records the real path of the project together with the device and the inode of the folder. Edits, a `git pull` and new instances do not end the approval. A copy, a clone or a git worktree is another folder and needs its own approval. The same holds for another folder put at the approved path.

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect reading-list reading >/dev/null
-->
<!-- run -->
```sh
cp -r ../wiki ../copy && cd ../copy
flowkit status
```

<!-- output -->
```
root: /home/you/copy
approved: false
hint: 'A person must review this project and run: flowkit allow'
```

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
    root: /home/you/copy
```

In a project without approval every command that would give its texts, notes, maps or state answers `project_not_approved` and changes nothing. `status` answers with the three fields above and nothing from the project. `extensions` lists what is installed on the machine and leaves out the field `project`. `validate` needs no project at all. The plugins tell a new session the one line with `flowkit allow`.

A moved project loses its approval, because its path is another one. The same folder moved back to the recorded path is approved again without a question.

`flowkit revoke` ends the approval of a project. It leaves every file as it is, so `flowkit allow` brings the project back in the same form:

<!-- run -->
```sh
cd ../wiki
flowkit revoke
```

<!-- output -->
```
Stop giving the texts of this project to agents:
  project: /home/you/wiki

Type yes to go on: yes
root: /home/you/wiki
approved: false
changed: true
```

A withdrawal of something that was not approved is no error: the answer has `changed: false`.

<!-- run -->
```sh
flowkit revoke | tail -1
flowkit allow
```

<!-- output -->
```
changed: false
Let agents read the texts of this project:
  project: /home/you/wiki
  description: Личная вики
  instances:
    reading (reading), reading-list@1.0.0
  extensions:
    reading-list@1.0.0 from /home/you/flowkit/examples/extensions/reading-list

Type yes to go on: yes
root: /home/you/wiki
approved: true
...
```

## The code of an installed extension

Code means the operations of an extension, also those that a change rule starts, and its programs. An extension without operations and programs has no code to approve: `code_approved` is `true` for it. The same holds for extensions that come with FlowKit.

The approval of installed code is bound to one version and to the digest of all its files; [What is guaranteed when an extension is installed?](installing-extensions.md) says how the digest is built. Two versions of an extension need two approvals. If anything in the installed copy changes, a file of instructions included, the approval no longer fits:

<!-- run -->
```sh
echo "# edited" >> "$FLOWKIT_HOME/data/extensions/reading-list/1.0.0/operations/next.py"
flowkit extensions
```

<!-- output -->
```
core: core@1.0.0
installed:
- extension: reading-list@1.0.0
...
  code_approved: false
  modified: true
...
```

<!-- run: fails -->
```sh
flowkit call reading next --request-id monday-1
```

<!-- output -->
```
error:
  code: code_not_approved
  message: 'The code of reading-list@1.0.0 is not approved on this machine. A person must review it and run: flowkit approve reading-list@1.0.0'
  details:
    extension: reading-list@1.0.0
    command: flowkit approve reading-list@1.0.0
```

The refusal comes before the operation starts: nothing ran, the state is unchanged, and the same call may be repeated once a person has approved the code. A repeated call whose result is already recorded is refused in the same way while the code is not approved.

A person has two ways back. `flowkit install` with the original source restores the files and approves them. `flowkit approve` accepts the files as they are now; it shows the digest and every operation with its file before it asks.

<!-- run -->
```sh
flowkit approve reading-list
```

<!-- output -->
```
Let agents run these operations as programs on this computer:
  extension: reading-list@1.0.0
  description: Keep a queue of things to read and turn each into a short summary
  digest: <digest>
  operations:
    next (operations/next.py): Return the item that is being read, or start the next waiting one, by priority and then in order
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the works and the queue

Type yes to go on: yes
extension: reading-list@1.0.0
digest: <digest>
approved: true
approved_operations:
- name: next
...
```

`flowkit sync` installs what a project declares but approves no code. Its answer names the extensions with `code_approved: false`, and the person approves each of them.

Programs need the same approval, but it does not let an agent start one. A program is started by a person or by a service that a person switched on.

`approve` and `unapprove` refuse these requests and change nothing:

| Code | Condition |
|---|---|
| `invalid_request` | neither an extension nor `--path` is given, or both are |
| `extension_not_installed` | the named extension or version is not installed |
| `version_required` | several versions are installed and none is named; use `<extension>@<version>` |

## The code of a working folder

An extension used [from its folder](../concepts/working-mode.md) changes while it is written, so a digest would end the approval at every edit. `flowkit approve --path <folder>` therefore approves the folder itself, by path, device and inode. The question says so: "now and after any change in it".

<!-- setup
flowkit disconnect reading >/dev/null
cp -r ~/flowkit/examples/extensions/reading-list tools
flowkit connect ./tools reading >/dev/null
flowkit approve --path tools >/dev/null
-->
<!-- run -->
```sh
echo "# edited" >> tools/operations/next.py
flowkit status
```

<!-- output -->
```
...
extensions:
- id: reading-list
  working: true
  path: tools
  version: 1.0.0
  code_approved: true
...
```

This is a wide approval: whoever can write into the folder, an agent too, decides what runs. Withdraw it with `flowkit unapprove --path <folder>` when the extension is finished, and install the extension.

The approval belongs to the folder and not to a project. If the folder lies outside a project, the approval also lets every project of the user read the extension from there; no `allow-path` is needed for it.

## Paths outside the project

`flowkit allow-path <file or folder>` lets one project use one path outside itself. The path must exist, and symbolic links in it are followed before it is stored. An approved folder covers everything in it, now and later. An approved file covers only itself and stays approved when an editor replaces it. Another project that names the same path needs its own approval. What such a path may be used for, and which paths nobody can approve, is in [Which paths may FlowKit read and write?](paths.md).

## Where approvals are kept

Each approval of a project, of code, of a path, of a secret and of a service is one small file in `~/.config/flowkit/approvals/`, or in `config/approvals/` below `$FLOWKIT_HOME` if that is set. The external service is a line in the [config.yaml of the user](config-yaml.md) instead.

<!-- run -->
```sh
cat "$FLOWKIT_HOME"/config/approvals/code-*
```

<!-- output -->
```
extension: reading-list@1.0.0
digest: <digest>
```

The files are no interface: change approvals with the commands. FlowKit accepts an approval only from a regular file that belongs to the user, that nobody else can write, and that is reached without a symbolic link. Otherwise every command that needs it answers `invalid_approvals` and names the file:

<!-- run: fails -->
```sh
chmod 666 "$FLOWKIT_HOME"/config/approvals/project-*
flowkit open
```

<!-- output -->
```
error:
  code: invalid_approvals
  message: An approval must be a private file of the user.
...
```

`invalid_approvals` is also the answer when the folder for approvals lies inside the project. Otherwise the project could bring approvals along.

## What an approval does not guarantee

- **It is no sandbox.** Approved code runs with all rights of the user. FlowKit checks which code runs, not what the code does.
- **The approval of a project does not follow its texts.** After a `git pull` the rules of an instance may say something else, and agents get them without a new question. Look at such changes as you look at changed code.
- **It is not shared.** Another user, another machine and another `FLOWKIT_HOME` start without approvals. There is no command that copies them.
- **It does not stop the user's own tools.** An agent with a shell can read files of an unapproved project directly. FlowKit only refuses to give their content.

Why the approvals lie outside the project is explained in [Почему разрешения хранятся на машине, а не в проекте?](../decisions/approvals-outside-the-project.md).
