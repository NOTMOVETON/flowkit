# Where are secrets kept, and which files count as one?

A secret is an ordinary file, and its name is the path of that file inside a store. There are two stores: the folder `.secrets/` in the project, which is asked first, and the folder `secrets/` in the configuration of the user, which serves all projects. FlowKit gives the names and the paths of these files to agents, never their content, and nothing inside `.secrets/` can become a note, a text or an instance.

Why secrets have names and grants is in [What is a secret, and who gets to see it?](../concepts/secret.md). How a key gets from its owner to an extension step by step is in [How do I give a key to an extension?](../scenarios/give-secret.md).

## The two stores

| | Store of the project | Store of the user |
|---|---|---|
| Folder | `.secrets/` in the root of the project | `~/.config/flowkit/secrets/`, or `$XDG_CONFIG_HOME/flowkit/secrets/`; with `FLOWKIT_HOME` set, `$FLOWKIT_HOME/config/secrets/` |
| Serves | This project | All projects of this user |
| Written by | `flowkit set-secret <name>` | `flowkit set-secret <name> --user` |
| Name in answers | `project` | `user` |

A name is looked up in the project first, then with the user. The first store that has the file wins, and the other one is not asked. So a project can use a key of its own under the name that other projects take from the user. A secret that was allowed from the store of the user does not switch over silently when a file of the same name appears in the project: the [permission ends](secret-grants.md).

One lookup goes the other way round. A key that the user names in the settings of an external search service is taken from the user first, so that a project cannot put another account in its place ([When may the text of a note leave the machine?](note-texts-leaving.md)).

There is no encryption. A secret is protected by the rights of its file, like a key in `~/.ssh`.

## Names

A name is a plain relative path: `signing-key`, `ssh/robot`, `telegram/bot.json`. Folders in it are allowed and have no meaning for FlowKit. Everything that is not the simplest form of a path inside the store is refused with `invalid_path`: `../key`, `/etc/key`, `./key`, `a//b`, `a/`, a backslash, an empty name.

The name of a secret has nothing to do with the name under which an extension asks for it; an instance connects the two ([How long does the permission to use a secret hold?](secret-grants.md)).

`.gitignore`, `.gitattributes` and `.gitkeep` in a store describe the folder. The lists of `flowkit secrets` leave them out, and `set-secret` refuses such a name with `invalid_path`, so that it never replaces the file that keeps the secrets out of git.

## Storing one

Only a person can run `set-secret`, in a terminal. It shows what it is about to do, asks for a `yes`, and then for the value, which does not appear while it is typed. With `--from-file` it copies a file instead.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
printf 'made-up-key\n' > ~/key.txt
-->

<!-- run -->
```sh
flowkit set-secret signing-key --from-file ~/key.txt
stat -c '%A %n' .secrets .secrets/signing-key
cat .gitignore
```

<!-- output -->
```
Store a secret:
  secret: signing-key
  store: project, for this project
  file: /home/you/wiki/.secrets/signing-key
  content: the file /home/you/key.txt

Type yes to go on: yes
secret: signing-key
store: project
path: /home/you/wiki/.secrets/signing-key
replaced: false
drwx------ .secrets
-rw------- .secrets/signing-key
.flowkit/
.secrets/
```

What is guaranteed:

- The file gets the mode 600 and a new folder the mode 700: only this user can read them. This holds also when the command replaces a file that was open to others.
- The file is replaced as a whole. An interruption leaves the old secret or the new one.
- A typed value is stored without space around it. A file is copied byte for byte, so a key with several lines, a JSON file or a binary file works, up to 16 MiB (`file_too_large`).
- An empty value is refused with `invalid_value`, and nothing is stored.
- A name under which a link or a folder lies is refused with `invalid_path`: the command replaces only ordinary files. Remove the link first.
- When the command creates `.secrets/`, it adds the folder to `.gitignore` of the project. **A folder that exists already is left as it is**, whether git ignores it or not, and FlowKit does not warn. If you made the folder yourself, check `.gitignore` yourself.
- The answer holds `secret`, `store`, `path` and `replaced`, never the value. The question names the file that is copied, not its content.

`--user` works outside a project too. Without it and without a project the error is `project_not_found`.

You may also put a file into the folder by hand; the command adds only the checks and the rights. To rename or delete a secret, move or delete its file. There is no command for it, and FlowKit keeps no copy.

## Links

| What lies there | What FlowKit does |
|---|---|
| The store itself is a link or a file | `invalid_secret` for every name that is looked up in it and for `set-secret`: a store has to be a real folder. `flowkit secrets` still lists everything else, and under `unusable_stores` what is wrong and how to repair it |
| A link to another file of the same store | Used, so one key can have two names |
| A link that leads out of the store | `invalid_secret`; the other store is not asked |
| A folder where the name expects a file | As if there were no secret |

The third case stops instead of going on to the next store, because the owner meant this name to be answered here. Put the file itself into the store.

<!-- run: fails -->
```sh
ln -s ~/key.txt .secrets/telegram
flowkit secrets --path telegram
```

<!-- output -->
```
error:
  code: invalid_secret
  message: The secret telegram (project store) is a link that leads out of its store. Put the file itself there.
  details:
    secret: telegram
    store: project
```

## The path for another program

Many programs take a key as a file. `flowkit secrets --path <name>` gives the absolute path, with links followed, so an agent can pass it on without reading it. Like every command that tells an agent something about a project, it needs an approved project, also for a secret of the user:

<!-- run -->
```sh
flowkit secrets --path signing-key
```

<!-- output -->
```
secret: signing-key
store: project
path: /home/you/wiki/.secrets/signing-key
```

An agent then runs, for example, `ssh -i <path> robot@…`. This needs no permission by `allow-secret`: that one concerns the code of extensions. A name that no store has gives `secret_missing` with the `command` for the person.

**Only a rule keeps the agent from reading that file.** The agent runs with the rights of the user, so the system would let it. The standard rules of Core tell it never to read, print or copy the content of a secret. Keep a key that must not depend on such a rule outside the reach of the user account in which the agent runs.

## Which secrets are there

`flowkit secrets` lists what the instances need and how each need is met; those fields are explained in [How long does the permission to use a secret hold?](secret-grants.md). Two further lists name the files that no need of an instance uses:

<!-- run -->
```sh
flowkit secrets
```

<!-- output -->
```
needs: []
unbound_project:
- signing-key
```

| Field | Meaning |
|---|---|
| `needs` | One entry for each need of the instances; empty here, since no instance needs a secret |
| `unbound_project` | Names in the store of the project that no need uses |
| `unbound_user` | The same for the store of the user |
| `unusable_stores` | A store that is a link or a file: `store`, `code` and a `message` with the way to repair it. Absent when both stores are in order |
| `counts` | The sizes of the lists, when something was left out. Each list comes in pages of 50; `--limit` and `--offset` choose the page |

An unused name is not an error: a key for `ssh` is used by its path only. A link that leads out of its store is not listed. FlowKit tells neither the size nor the age of a secret; that a value is empty or too large for the code that needs it is a `problem` [of the need](secret-grants.md).

## Off limits for everything else

`.secrets` belongs, like `.git` and `.flowkit`, to the folders that no other mechanism of FlowKit touches, wherever a configuration may point:

| Mechanism | What happens |
|---|---|
| Finding notes, `check`, search, watching | The folder is skipped, so its files never appear |
| `register` and `describe` for a file in it | Refused with `ignored_path`; `--force` does not help |
| `places`, rules, project facts and texts in the configuration of an instance | The path is refused, and the instance is [disabled](broken-instances.md) until it is corrected |
| An instance or a working folder of an extension inside it | Refused with `invalid_path` |
| Files handed over with an [assignment](assignments.md) | Refused with `invalid_attachment` |
| Versions of a file for [`merge-file`](merging.md) | Refused with `invalid_path` |

These limits concern the path. FlowKit does not search notes, briefs or the state for texts that look like a key. If somebody writes a key into a note, it is a text like any other, with editions and a place in the search index.
