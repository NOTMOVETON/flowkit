# How do I upgrade FlowKit itself?

Pull the checkout, run the install script again with `--force`, update the plugin of your agent environment and start a new session. In Codex review the hooks again when it asks. Your projects, installed extensions, approvals and secrets stay as they are; extensions are upgraded separately, [project by project](upgrade-extension.md).

You are the owner of a machine where FlowKit was installed from the checkout `~/flowkit`, and you want its newer version.

## Upgrade the program and the plugin

```sh
git -C ~/flowkit pull
~/flowkit/scripts/install.sh --force
claude plugin update flowkit@flowkit                  # Claude Code
codex plugin add flowkit-v2@flowkit-local             # Codex
```

Take the plugin line of the environment you use. The pull and the script need the network. The plugin lines were tried with a local checkout in Claude Code 2.1.358 and codex-cli 0.180.0: both put the version of the checkout in the place of the former one.

If you gave Codex the address of the repository instead of a checkout, run `codex plugin marketplace upgrade flowkit-local` before the Codex line, so that Codex fetches the new state. For a checkout that command fails with ``marketplace `flowkit-local` is not configured as a Git marketplace``, and you do not need it. The way through the address was not tried.

Two points about the second line:

- `--force` is needed, because the script otherwise leaves an installed program alone and ends with an error.
- If you use search by meaning on this machine, add `--semantic`: `~/flowkit/scripts/install.sh --force --semantic`. The script installs what this command line names, and without the option the search packages are not part of it.

Then start a new session. A running session keeps the hooks and the server it started with.

## Check the result

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit open --session a >/dev/null
-->

<!-- run -->
```sh
cd ~/wiki
flowkit --version
flowkit status
```

<!-- output -->
```
FlowKit 0.10.0
root: /home/you/wiki
approved: true
description: Личная вики
core: core@1.0.0
instances:
- address: robotics
  path: robotics
  extension: core@1.0.0
  description: Робототехника
broken: []
extensions: []
...
```

The goal is reached when `--version` shows the new number, `broken` is empty and no extension is reported as unusable. An extension that asks for another version of Core than the new program has is switched off with `core_incompatible`; install a version of the extension that fits, and [upgrade the project to it](upgrade-extension.md).

## What a new version may ask of you

**Another default model for search.** The model you downloaded stays. When a new version prefers another one and you have not chosen a model yourself, `flowkit status` or a search says so once on this machine:

```
search_hint: 'The default model for search by meaning is now embeddinggemma-2, which finds clearly more. Until it is there, search goes by words only. A person can switch with two commands: flowkit fetch-model, then flowkit index sync. To stay with the former one: flowkit config search.model multilingual-e5-small'
```

Decide then. Until you do one of the two, search finds by words only.

**A new index.** When a version changes how notes are indexed, the search index is rebuilt by itself; with search by meaning the vectors are computed again, which [takes time](search-by-meaning.md).

## There is no way back inside a project

A newer FlowKit may change the local database of a project under `.flowkit/`. An older program then refuses it:

<!-- run: fails -->
```sh
python3 -c 'import sqlite3; db = sqlite3.connect(".flowkit/store.sqlite3"); db.execute("update areas set version = 99"); db.commit()'
flowkit open --session b
```

<!-- output -->
```
error:
  code: incompatible_store
  message: A newer FlowKit has changed the delivery tables of the project database. Update FlowKit.
  details:
    area: delivery
```

(The first line of the example only imitates a database written by a newer version.) Install the newer program again. If you must stay on the older one, the database can be removed with the folder `.flowkit/`, at [the cost listed there](repair-project.md); notes, maps and state do not depend on it.

Other programs that call `flowkit` for you, such as a [program kept running](keep-program-running.md), use the new version from their next start; restart a running one.
