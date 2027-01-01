# Which folders and files does FlowKit use, and what goes into git?

FlowKit writes to two places: the folder of the project, and a few folders of the person who uses it. Everything that makes up the project, the configuration, the maps, the state and the notes, lies in the project as ordinary files and belongs into git. Two folders in the project stay out: `.flowkit/`, the memory of this machine, and `.secrets/`, unless you decide otherwise about the second. What a person approved, installed and set up lies outside every project and is not shared by cloning.

## In the project

```
wiki/
  flowkit.yaml            extensions with versions, connected instances
  robotics/               an instance
    instance.yaml         extension, description, settings, local rules
    map.yaml              what FlowKit knows about folders and notes
    обзоры/Обзор DDS.md   notes, in folders of your choice
    state/works.yaml      live works
    archive/              closed works and old editions that something names
    arm/                  a nested instance, address robotics.arm
  .secrets/               keys and login files for code, if there are any
  .flowkit/               memory of this machine
  .gitignore              has a line for .flowkit/, and one for .secrets/ once it exists
  .gitattributes          lets git merge maps and state with FlowKit
```

| File or folder | Appears with | In git |
|---|---|---|
| [`flowkit.yaml`](flowkit-yaml.md) | `init` | yes |
| [`instance.yaml`](instance-yaml.md), [`map.yaml`](map-yaml.md) in the folder of each instance | `connect` | yes |
| `state/` of an instance | `connect`, empty; [`works.yaml`](works-yaml.md) and the others with the first write | yes |
| `archive/works.yaml` of an instance | the first closed work | yes |
| `archive/editions/<id>/<edition>.<ending>` | the first link or closed work that names an edition, see [When is the text of an old edition kept](editions.md) | yes |
| `.gitignore`, `.gitattributes` | `init` in a git repository, and `setup-git`; other lines in them stay | yes |
| `.secrets/` | the first secret that is stored for the project | no |
| `.flowkit/` | `init` | no |
| `AGENTS.md`, `CLAUDE.md` | yours. `init --agents-file` adds one line to them, and makes `AGENTS.md` if there is none | yes |

`state` and `archive` may lie elsewhere if `places` in `instance.yaml` says so. Notes may lie anywhere in the folder of their instance. FlowKit creates no folders for them, and it writes nothing into them.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
-->
<!-- run -->
```sh
flowkit init
flowkit connect core robotics
flowkit set robotics works.обзор title="Обзор DDS"
git add --all && git status --short
```
<!-- output -->
```
...
A  .gitattributes
A  .gitignore
A  flowkit.yaml
A  robotics/instance.yaml
A  robotics/map.yaml
A  robotics/state/works.yaml
```

`git add --all` leaves out `.flowkit/`, because `init` has put it into `.gitignore`.

### What `init` does to git

Outside a git repository `init` creates `flowkit.yaml` and `.flowkit/`, and nothing else. If you make a repository later, run [`flowkit setup-git`](../reference/commands/state.md#setup-git): it puts `.flowkit/` into `.gitignore` too and does the rest of what follows.

In a repository it also does two things for merging. Into `.gitattributes` it writes one line for each map and each file of the state, between two comment lines:

<!-- run -->
```sh
cat .gitattributes
git config --local merge.flowkit.driver | cut -d';' -f1
```
<!-- output -->
```
# FlowKit merges these files by record and field. The command setup-git keeps this list.
/robotics/archive/works.yaml merge=flowkit
/robotics/map.yaml merge=flowkit
/robotics/state/works.yaml merge=flowkit
# End of the FlowKit list.
o=$(flowkit merge-file -- %O %A %B %P 2>&1)
```

And in the configuration of this clone, `.git/config`, it names the program that merges these files. Git does not copy this part when somebody clones the repository, so there `status` and the project entry show a `git_hint` until `flowkit setup-git` is run. FlowKit keeps the list between the two comment lines up to date when instances are connected, disconnected and upgraded. Write your own lines above or below them. What merging does is described in [How does FlowKit merge maps and state of two branches](merging.md).

### The line for agents without a plugin

`init` returns under `agents_line` one line that tells an agent to begin with `flowkit open`, and the files it belongs into: `AGENTS.md`, and `CLAUDE.md` if there is one. With `--agents-file` it adds the line where it is missing and names the changed files in `agents_files_updated`. While neither file names FlowKit, `status` reminds of it in `agents_hint`.

### Secrets and git

When FlowKit creates `.secrets/`, it adds it to `.gitignore`. It does not touch the entry of a folder that exists already, so if you removed the line on purpose, for example because the files are encrypted in git, it stays removed. Each file is one secret, and its path in the folder is the name. `.gitignore`, `.gitattributes` and `.gitkeep` in it do not count as secrets. More is in [Where are secrets kept](secret-stores.md).

## `.flowkit/`: the memory of this machine

Do not read, edit or share this folder; its form may change with any version. It is named here so that you can recognize it:

| In `.flowkit/` | Content |
|---|---|
| `store.sqlite3`, while in use also `store.sqlite3-wal` and `store.sqlite3-shm` | Sessions and what they were told and are bound to, assignments, notices, running programs, answers of operations that were called with a request id |
| `shadow/<address>/<id>` | The registered text of each note. From it come the difference to a changed file and `revert` |
| `digests.json`, `maps.json` | Checksums of files and maps read before, so that an unchanged file is not read again |
| `index/` | The search index |
| `signals/` | One small file for each session, which changes when there is news for it |
| `tasks/` | One file for each operation that is running |
| `lock`, `store.lock` | Empty files by which commands wait for each other |

Without this folder nothing of the notes, maps and works is lost, and the next command makes a new one. What is lost: sessions have to be opened again, open assignments and notices are gone, and a note that was changed but not registered has no registered text to compare with. What can be made again, and how, is told in [Where is what stored, and what survives when it is lost](../architecture/stored-state.md).

Do not put a project into a folder that is synchronized between machines while commands run on both: the store is a database, and the locks hold on one machine only. Use git to exchange a project.

## In the folders of the user

| Folder | Usual place | Moved by |
|---|---|---|
| Configuration | `~/.config/flowkit/` | `XDG_CONFIG_HOME` |
| Data | `~/.local/share/flowkit/` | `XDG_DATA_HOME` |
| Cache | `~/.cache/flowkit/` | `XDG_CACHE_HOME` |

| File or folder | Content |
|---|---|
| Configuration: [`config.yaml`](config-yaml.md) | Your settings for all projects |
| Configuration: `secrets/` | Secrets for all your projects, one file each |
| Configuration: `approvals/` | What you approved: projects, code of extensions, paths outside a project, uses of secrets, services. One file for each |
| Data: `extensions/<id>/<version>/` | Installed extensions: a copy of each folder without hidden files, `__pycache__` and `node_modules` |
| Data: `extensions/index.yaml` | For each installed version its source, checksum and time, and whether the source was given as a relative path |
| Data: `sessions/` | Which project and folder each conversation works in. Dropped after 30 days without use |
| Cache: `models/` | Models for search by meaning, about 140 to 350 megabytes each. `flowkit fetch-model` gets them again |

FlowKit creates `secrets/` and `approvals/` as private: folders with the mode `0700`, files with `0600`. Do not edit approvals by hand. A file there that is a link or can be written by others, and a folder `approvals/` that others can read, are refused with `invalid_approvals`, because everything a program may do on this machine depends on it. Use the commands in [What must a person approve](approvals.md).

One file lies outside these folders. [`service-enable`](services.md) writes `~/.config/systemd/user/flowkit-<program>-<12 hex digits>.service` for a program that systemd keeps running, and `service-disable` removes it. If `XDG_CONFIG_HOME` is set, `systemd/user/` lies there instead of in `~/.config`.

Deleting the cache costs only a new download. Deleting the data folder removes installed extensions, which [`flowkit sync`](../reference/commands/project.md#sync) installs again for each project. Deleting the configuration folder takes back all approvals and deletes your secrets, which nothing brings back.

### `FLOWKIT_HOME`

If the variable `FLOWKIT_HOME` is set and not empty, all three folders are `config`, `data` and `cache` in it, and the XDG variables do not count. This gives a FlowKit that knows nothing of your usual one, for trials and tests:

<!-- run -->
```sh
FLOWKIT_HOME=$(mktemp -d) flowkit status
```
<!-- output -->
```
root: /home/you/wiki
approved: false
hint: 'A person must review this project and run: flowkit allow'
```

The project is the same, but nobody has approved it there. The variable has to be set for every command that belongs to the trial, also for an agent and its server. Not moved by it are the project itself with its `.flowkit/`, and the files of systemd.

The configuration has to lie outside the project (`invalid_approvals`), because otherwise a cloned project could bring its own approvals. And the places have to be absolute paths without `..`, also those of the XDG variables:

<!-- run: fails -->
```sh
FLOWKIT_HOME=trial flowkit status
```
<!-- output -->
```
error:
  code: invalid_path
  message: User folders must be absolute and canonical.
  details:
    path: trial/config
```

## Which files FlowKit never writes

FlowKit does not change the text of a note, except when you ask for it with `revert`. It does not write into the folder that `project.code` names, or into the configuration of the agent environment. A path outside the project is read or written only after a person has allowed it, see [Which paths may FlowKit read and write](paths.md). Handlers and programs of extensions are ordinary code and are not held to this: what they may do is decided when a person approves them.
