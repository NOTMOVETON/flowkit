# How do I try an extension from a folder without installing it?

Give `connect` the folder where you would give an id: `flowkit connect ./naming names`. This is working mode: FlowKit reads the folder as it is at that moment, so every edit counts at once, with no version to raise and no `install`. A folder that lies outside the project, and the code of a folder that lies anywhere, need `flowkit approve --path <folder>` from you first.

You are the owner, and you are writing an extension or have just been given one. You want to see it work in your own project before you install it. The goal is reached when its instance works and your latest edit is in what the agent gets. The examples use two extensions of the repository cloned to `~/flowkit`: `minimal`, which has one skill and no code, and `signature`, which has an operation.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
-->

## A folder without code, inside the project

<!-- run -->
```sh
cd ~/wiki
cp -r ~/flowkit/examples/extensions/minimal naming
flowkit validate ./naming
flowkit connect ./naming names
cat flowkit.yaml
```

<!-- output -->
```
valid: true
extension: minimal@1.0.0
description: Name things so that a newcomer understands them
skills:
- name
operations: []
programs: []
...
address: names
path: names
extension: minimal@1.0.0
reconnected: false
working: true
initialize: ext:core.initialize
initialize_from: names
format: 2
description: Личная вики
extensions:
  minimal:
    path: naming
instances:
  - names
```

`validate` checks the folder and lists what it offers without connecting it. In `flowkit.yaml` the extension has a `path` instead of a `version` and a `source`; a `./` or a `/` in the argument of `connect` is what makes it a folder and not an id.

## Edit and see it

<!-- run -->
```sh
sed -i 's/^description: .*/description: Подбор имён/' naming/extension.yaml
flowkit open names
```

<!-- output -->
```
...
# names

Extension: minimal@1.0.0, working folder
Folder: `/home/you/wiki/names`

Подбор имён

## Skills

- `names.name` — Suggest a name for a thing, with the reason and the names that were rejected
...
```

Nothing was reinstalled. An edit of a manifest, a text, a contract or a handler counts from the next command. The texts of a skill are given in full every time it is opened, so the next `open` of the skill has your edit.

An edit that breaks the extension switches off its instances and nothing else, and names the fault:

<!-- run -->
```sh
echo 'colour: red' >> naming/extension.yaml
flowkit status
sed -i '/^colour:/d' naming/extension.yaml
```

<!-- output -->
```
...
broken:
- address: names
  path: names
  extension: minimal
  reason:
    code: invalid_fields
    message: 'Invalid fields in extension.yaml: unknown colour.'
...
```

Correct the file and the instance works again, with no other step.

## A folder with code

Code is another matter, because an operation is a program that runs with your rights. A folder inside the project connects, and its operations do not run:

<!-- run -->
```sh
cp -r ~/flowkit/examples/extensions/signature sigs
flowkit connect ./sigs signed
```

<!-- output -->
```
...
notices:
- code: code_not_approved
  message: 'The code of signature will not run until a person runs: flowkit approve --path /home/you/wiki/sigs'
```

<!-- run: fails -->
```sh
flowkit call signed sign '{text: "Оплачено"}' --request-id first
```

<!-- output -->
```
error:
  code: code_not_approved
  message: 'The code of signature@1.0.0 is not approved on this machine. A person must review it and run: flowkit approve --path /home/you/wiki/sigs'
...
```

Read the code, then approve the folder in your terminal:

<!-- run -->
```sh
flowkit approve --path sigs
flowkit disconnect signed
```

<!-- output -->
```
Let agents run the operations of this folder as programs on this computer, now and after any change in it:
  extension: signature@1.0.0
  description: Sign a text with a key, so that a service which has the same key can check where it came from
  folder: /home/you/wiki/sigs
  operations:
    sign (operations/sign.py): Return the HMAC-SHA256 signature of a text Asks for secrets: signing-key.

Type yes to go on: yes
...
```

The question means what it says. The approval of an installed extension is of exact files; the approval of a working folder is of the folder, so **after it, whoever can write into that folder chooses what runs on your computer**, an agent included. Approve only a folder whose future edits you are ready to run unread. An operation that needs a secret, as this one does, also needs [your permission for the secret](give-secret.md).

## A folder outside the project

A folder outside the project is not read at all before you approve it, whether it has code or not:

<!-- run: fails -->
```sh
cp -r ~/flowkit/examples/extensions/signature ~/signature
flowkit connect ~/signature signed
```

<!-- output -->
```
error:
  code: path_not_approved
  message: 'The working folder /home/you/signature lies outside the project. A person can approve it with: flowkit approve --path /home/you/signature'
...
```

After `flowkit approve --path ~/signature` the same `connect` works. One approval covers both reading the texts and running the code. To take it back:

<!-- run -->
```sh
flowkit approve --path ~/signature
flowkit connect ~/signature signed
flowkit unapprove --path ~/signature
flowkit status
```

<!-- output -->
```
...
broken:
- address: signed
  path: signed
  extension: signature
  reason:
    code: path_not_approved
    message: 'The working folder /home/you/signature lies outside the project. A person can approve it with: flowkit approve --path /home/you/signature'
...
```

The instance and its files stay; approve the folder again, or disconnect the instance.

## Between a folder and an installed version

A project uses each extension in one way at a time: from one folder, or as one installed version. A second `connect` that would mix them is refused. The simplest way to switch is to disconnect every instance of the extension and connect again; the folders of the instances keep their notes and state.

<!-- run -->
```sh
flowkit disconnect signed
flowkit disconnect names
flowkit install ./naming
flowkit connect minimal names
cat flowkit.yaml
```

<!-- output -->
```
...
reconnected: true
...
format: 2
description: Личная вики
extensions:
  minimal:
    version: 1.0.0
    source: naming
    digest: <digest>
instances:
  - names
```

<!-- run: fails -->
```sh
flowkit connect ./naming other
```

<!-- output -->
```
error:
  code: extension_mismatch
  message: The project already uses minimal@1.0.0. All instances of an extension share one version.
...
```

With many instances, edit the entry of the extension in [`flowkit.yaml`](../contracts/flowkit-yaml.md) instead: replace `version` and `source` by `path: naming`, or the other way round. `flowkit upgrade` does not do this: a working folder has no fixed version, and `upgrade` refuses it with `invalid_request`.

A project that names a folder carries that line in git. On another machine the folder has to be there and, when it has code or lies outside the project, has to be approved again: [moving to another machine](open-project-elsewhere.md). When the extension is ready, [publish it](publish-extension.md). What working mode is and where it ends: [working mode](../concepts/working-mode.md). Arguments: [`validate`](../reference/commands/extensions.md#validate), [`approve`](../reference/commands/extensions.md#approve), [`unapprove`](../reference/commands/extensions.md#unapprove).
