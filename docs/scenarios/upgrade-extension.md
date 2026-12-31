# How do I move a project to a new version of an extension?

Install the new version on your machine, which changes no project, then run `flowkit upgrade <id>` in the project, in your own terminal. All instances of the extension that FlowKit can read move together or none does; when the version has to convert the state of the instances, it does so in the same command, and nothing is written if any of them fails.

You are the owner. Your project has an instance `reading` of the extension `reading-list` 1.0.0, with two texts in its queue and a local rule that replaces one of its texts. You have got version 1.1.0 in the folder `~/reading-list-1.1`. It adds the field `kind` to the queue, converts the existing records, and gives up on a record that has no link.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list reading --description "Что прочитать"
cat >> reading/instance.yaml <<'YAML'
skills:
  read:
    replace:
      summary_form: {text: "Пиши краткое изложение на русском."}
YAML
flowkit set reading queue.dds title="DDS" link=https://example.org/dds.pdf status=waiting
flowkit set reading queue.qos title="QoS" status=waiting
cp -r ~/flowkit/examples/extensions/reading-list ~/reading-list-1.1
cd ~/reading-list-1.1
sed -i 's/^version: .*/version: 1.1.0\nmigrate: migrate/' extension.yaml
sed -i 's/^operations:/operations:\n  migrate:\n    description: Give every queue item its kind\n    inputs: contracts\/versions.yaml\n    outputs: contracts\/moved.yaml\n    handler: operations\/migrate.py/' extension.yaml
printf '  kind: {type: string, enum: [paper, page], description: Where it is published}\n' >> contracts/queue-item.yaml
printf -- '- End with what to read next.\n' >> instructions/summary-form.md
printf 'required: [from, to]\nproperties: {from: The version the state has, to: The version it gets}\n' > contracts/versions.yaml
printf 'required: [items]\nproperties: {items: {type: integer, description: How many items got a kind}}\n' > contracts/moved.yaml
cat > operations/migrate.py <<'PY'
import json, sys

queue = json.load(sys.stdin)["state"].get("queue", {})
for name, item in queue.items():
    if "link" not in item:
        sys.exit(f"{name} has no link")
    item["kind"] = "paper" if item["link"].endswith(".pdf") else "page"
json.dump({"result": {"items": len(queue)}, "state": {"queue": queue}}, sys.stdout)
PY
cd ~/wiki && git add -A && git commit -qm before
-->

## Repair broken instances first

Run `flowkit status` and look at `broken`. An instance that is listed there with `extension: null`, because its `instance.yaml` has a fault or its folder is gone, is passed over by `upgrade`: the command succeeds and does not name it. The new version then holds for that instance too, but its state was not converted. [Repair](repair-project.md) or disconnect each of them before you go on: [which instances an upgrade covers](../contracts/upgrading-extensions.md).

## Install the new version

<!-- run -->
```sh
cd ~/wiki
flowkit install ~/reading-list-1.1
flowkit status
```

The question and the answer of `install` are those of [a first installation](connect-extension.md). Both versions are now on the machine, and the project still uses the one that `flowkit.yaml` names:

<!-- output -->
```
...
extensions:
- id: reading-list
  version: 1.0.0
...
```

## Upgrade

<!-- run: fails -->
```sh
flowkit upgrade reading-list
```

`upgrade` shows the version you leave, the one you get and all code of the new one, and waits for your `yes`. Then it tries the conversion. The code was approved when you ran `install`; a version that reached the machine by `sync` needs `flowkit approve <id>@<version>` before it can convert anything. Here one record has no link:

<!-- output -->
```
error:
  code: upgrade_failed
  message: 'Nothing was changed. reading cannot move to reading-list@1.1.0: The operation ended with the exit code 1.'
  details:
    extension: reading-list
    to: 1.1.0
    instances:
    - instance: reading
      problem:
        code: handler_failed
        message: The operation ended with the exit code 1.
        details:
          exit_code: 1
          stderr: qos has no link
...
```

"Nothing was changed" covers `flowkit.yaml` and every file of state. `instances` lists each instance that cannot move, with its own reason, so you see them all at once. What the extension printed is under `stderr`.

Give it what it asks for and run the command again:

<!-- run -->
```sh
flowkit set reading queue.qos link=https://example.org/qos
flowkit upgrade reading-list
```

<!-- output -->
```
...
Switch the instances of an extension in this project to another version; its operation migrate may change their state:
  project: /home/you/wiki
  from: reading-list@1.0.0
  extension: reading-list@1.1.0
  description: Keep a queue of things to read and turn each into a short summary
  digest: <digest>
  operations:
    migrate (operations/migrate.py): Give every queue item its kind
    next (operations/next.py): Return the item that is being read, or start the next waiting one, by priority and then in order
  programs, which only you start:
    board (python3 programs/board.py): A page in the browser with the works and the queue

Type yes to go on: yes
extension: reading-list
from: 1.0.0
to: 1.1.0
status: upgraded
instances:
- instance: reading
  migrated: true
  result:
    items: 2
replacements_to_review:
- instance: reading
  skill: read
  assembly: summary_form
code_approved: true
```

## Check the result

<!-- run -->
```sh
grep -A3 '^extensions' flowkit.yaml
cat reading/state/queue.yaml
git status --short
```

<!-- output -->
```
extensions:
  reading-list:
    version: 1.1.0
    source: /home/you/reading-list-1.1
dds:
  title: DDS
  link: https://example.org/dds.pdf
  status: waiting
  kind: paper
qos:
  title: QoS
  link: https://example.org/qos
  status: waiting
  kind: page
 M flowkit.yaml
 M reading/state/queue.yaml
```

The goal is reached: the project names 1.1.0, the queue has the new field, and in git you see exactly what the upgrade touched. Commit these files together, so that the project never names one version while its state has the shape of another. On another machine `flowkit sync` then installs 1.1.0 from the recorded source; a folder outside the project, as here, is [a source that only this machine has](open-project-elsewhere.md).

`migrated: true` means that the new version has an operation that converts state. A version without one only has to be able to read the state as it is. The version you leave does not have to be installed any more.

## Compare what you replaced

Your replacement of `summary_form` stays in `instance.yaml` as you wrote it, and the new text of the extension does not appear in this instance. `replacements_to_review` names each replaced text that is different in the new version. See the replacement with `flowkit rules reading` and the new original in the skill opened without the instance:

<!-- run -->
```sh
flowkit open ext:reading-list.read
```

<!-- output -->
```
...
- short: up to 5 sentences. normal: up to one page. long: one section for each part of the source.
- End with what to read next.
...
```

Carry over what you want into your text, or remove the replacement. When the initial folders of the extension differ, the answer also has `layout_changes`: your map is not changed, so decide whether to make or describe those folders.

An `instance.yaml` that the new version cannot accept, for example one that replaces a text which the skill no longer uses, stops the upgrade with `upgrade_failed` and the problem `invalid_replacement`. Remove or move the replacement, then upgrade.

## Going back

`--to` names an installed version, older ones included:

<!-- run: fails -->
```sh
flowkit upgrade reading-list --to 1.0.0
```

<!-- output -->
```
error:
  code: upgrade_failed
  message: 'Nothing was changed. reading cannot move to reading-list@1.0.0: queue.dds: Additional properties are not allowed (''kind'' was unexpected)'
...
```

Going back is an upgrade like any other: the version you move to has to read the state, and it converts it only if it brings such an operation itself. 1.0.0 knows no `kind`. Right after an upgrade the simplest way back is git: restore `flowkit.yaml` and the folder of the state. Otherwise remove what the old version cannot read, here with `flowkit set reading queue.dds kind=` for each record, and repeat.

Without `--to` the command takes the newest installed version and never goes back by itself. When the project is already there, it answers `status: unchanged`. Other refusals:

| Error | Meaning | What to do |
|---|---|---|
| `extension_not_installed` | the version of `--to` is not on this machine | `flowkit install <source>` |
| `extension_not_declared` | `flowkit.yaml` does not name the extension | check the id with `flowkit extensions` |
| `invalid_request` | the project runs the extension [from a folder](try-extension-folder.md), which has no version | edit the folder; there is nothing to upgrade |
| `upgrade_failed` with `code_not_approved` | the code that converts is not approved on this machine | `flowkit approve <id>@<version>`, then upgrade again |

`upgrade` converts state only. Notes, maps and local rules are not changed by it. What it writes, in which order and with which checks: [upgrading extensions](../contracts/upgrading-extensions.md). How an extension declares the conversion: [migrating state](migrate-state.md). Arguments: [`upgrade`](../reference/commands/extensions.md#upgrade).
