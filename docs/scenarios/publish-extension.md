# How do I hand an extension out?

Put the folder into a git repository, tag every release, and give people the install command with the tag: `flowkit install git+<url>@<tag>#<folder>`. Raise `version` with every change you hand out. A person who installs sees your operations, programs and secrets and approves exactly that content; their projects stay on that version until they upgrade.

## Starting state

The author has a git repository `~/methods` with the folder `decisions`: one skill and one operation, `count`. It has been [checked](test-extension.md).

<!-- setup
mkdir ~/methods && cd ~/methods && git init -q
mkdir -p decisions/instructions decisions/operations decisions/contracts
printf '# Decide\n\nCompare the options and recommend one.\n' > decisions/instructions/decide.md
printf 'properties: {}\n' > decisions/contracts/nothing.yaml
printf 'required: [count]\nproperties: {count: {type: integer, description: Open questions}}\n' > decisions/contracts/count.yaml
printf 'import json, sys\njson.dump({"result": {"count": 0}}, sys.stdout)\n' > decisions/operations/count.py
cat > decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
requires: {core: ">=1.0"}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md

operations:
  count:
    description: Count the open questions
    inputs: contracts/nothing.yaml
    outputs: contracts/count.yaml
    handler: operations/count.py
Y
-->

## Release

<!-- run -->
```sh
cd ~/methods
flowkit validate decisions
git add decisions && git commit -qm "decisions 1.0.0" && git tag v1.0.0
```

<!-- output -->
```
valid: true
extension: decisions@1.0.0
...
```

Push the commit and the tag to a server that the others can reach, and give them the command:

```sh
flowkit install git+https://example.org/methods.git@v1.0.0#decisions
```

The part after `git+` is an address with one of the schemes `https`, `http`, `ssh`, `git` or `file`, then `@` with a tag, a branch or the full hash of a commit, then `#<folder inside the repository>` when the extension is not at its root. FlowKit uses the `git` of the computer and never asks for a password, so a private repository needs access that already works without a question.

`requires: {core: ">=1.0"}` says which Core the extension needs; a FlowKit with another one refuses to install it with `core_incompatible`.

What is in the folder is what people get. Hidden files, `__pycache__` and `node_modules` are left out; a symbolic link is refused. So keep keys and private data out of it, and add a README that says what the method is for, which secrets and outside tools it needs, and under which licence it is.

## What the other person does

A folder is a source too: it is copied as it is at that moment. A team that keeps the extension in the repository of the project installs it from there, and the rest of this page does that, with a copy in `vendor/`:

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir vendor && cp -r ~/methods/decisions vendor/
flowkit install ./vendor/decisions
flowkit connect decisions choices --description "Решения по роботу"
```

<!-- output -->
```
...
Install this extension for all your projects and let agents run its operations as programs on this computer:
  extension: decisions@1.0.0
  description: Prepare decisions and record them with their reasons
  source: /home/you/wiki/vendor/decisions
  digest: <digest>
  operations:
    count (operations/count.py): Count the open questions

Type yes to go on: yes
extension: decisions@1.0.0
...
address: choices
...
```

This is all a person is shown: names, handler files and descriptions, not the code. Operations run as programs of that person, so tell them where to read the code. With a git address the `source:` line shows the address ([installing and connecting](connect-extension.md)).

## A colleague clones the project

The project records the version and the source in `flowkit.yaml`, not the installed files:

<!-- run -->
```sh
cd ~/wiki
grep -A3 '^  decisions' flowkit.yaml
git add -A && git commit -qm "Project"
```

<!-- output -->
```
  decisions:
    version: 1.0.0
    source: vendor/decisions
    digest: <digest>
```

For an install from git the recorded source is the address, for example `git+https://example.org/methods.git@v1.0.0#decisions`. The digest is that of the files, so nobody gets other ones under the same version. On another computer a person restores what is recorded:

<!-- run -->
```sh
export FLOWKIT_HOME=$(mktemp -d)   # stands for the computer of the colleague
git clone -q ~/wiki ~/colleague && cd ~/colleague
flowkit allow
flowkit sync
flowkit approve decisions
```

<!-- output -->
```
...
Install the extensions of this project where they are missing; their code stays unapproved:
...
extensions:
- id: decisions
  status: installed
  version: 1.0.0
  code_approved: false
Let agents run these operations as programs on this computer:
  extension: decisions@1.0.0
...
approved: true
...
```

`sync` installs and approves nothing, so the colleague approves the code separately. This works only if the recorded source can be reached from that computer: a git address, or a folder written relative to the project, as `vendor/decisions` here. A folder outside the project that exists only on your computer cannot.

## The next release

Change a text and try to install it under the same number:

<!-- run: fails -->
```sh
cd ~/wiki
sed -i 's/recommend one\./recommend exactly one./' vendor/decisions/instructions/decide.md
flowkit install ./vendor/decisions
```

<!-- output -->
```
...
error:
  code: version_conflict
  message: decisions@1.0.0 is already installed with other content. Publish a new version or uninstall it first.
...
```

A new tag or another folder does not help: the `version` in the manifest tells releases apart. Raise it:

<!-- run -->
```sh
cd ~/wiki
sed -i 's/^version: .*/version: 1.0.1/' vendor/decisions/extension.yaml
flowkit install ./vendor/decisions
flowkit upgrade decisions
git add -A && git commit -qm "decisions 1.0.1"
```

<!-- output -->
```
...
status: installed
...
extension: decisions
from: 1.0.0
to: 1.0.1
status: upgraded
instances:
- instance: choices
  migrated: false
...
```

Installing 1.0.1 changed no project; `upgrade` did. If the form of the state changed, the version also needs [a migration](migrate-state.md). Tell owners to look at what they replaced in your instructions ([upgrading a project](upgrade-extension.md)).

## A source that moves on stops restoring

The recorded source has to keep giving the recorded version. Here the folder gets 1.1.0 and nobody upgrades the project:

<!-- run: fails -->
```sh
cd ~/wiki
sed -i 's/^version: .*/version: 1.1.0/' vendor/decisions/extension.yaml
git commit -qam "The folder moved on"
export FLOWKIT_HOME=$(mktemp -d)
git clone -q ~/wiki ~/later && cd ~/later
flowkit allow
flowkit sync
```

<!-- output -->
```
...
error:
  code: sync_failed
  message: 'Could not restore: decisions.'
...
        code: source_mismatch
        message: Expected decisions@1.0.1, but the source provides decisions@1.1.0.
...
```

The same happens to a git address without `@`: it gives the newest commit, so after your next release nobody can restore the old one. So name a tag in every command you publish, and never move a tag that somebody may have used.

## Examples to read

| Extension | What it shows |
|---|---|
| [`minimal`](../../examples/extensions/minimal/extension.yaml) | A manifest and one instruction |
| [`reading-list`](../../examples/extensions/reading-list/extension.yaml) | A brief with system fields and a setting, a `frame` skill, note types with templates, a relation, a change hint, a layout, works and a queue, an operation, a program, an `initialize` skill |
| [`signature`](../../examples/extensions/signature/extension.yaml) | An operation with a secret |
| [`authoring`](../../flowkit/extensions/authoring/README.md) | Skills that explain the manifest, contracts, operations and testing to agents |

What installing checks and guarantees is in [installing an extension](../contracts/installing-extensions.md).
