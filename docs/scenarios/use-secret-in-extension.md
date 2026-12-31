# How does an extension get a key?

Declare under `secrets` what the code needs, list the need in the operation or program that uses it, and read it from the environment: `FLOWKIT_SECRET_<NEED>` holds the text, `FLOWKIT_SECRET_<NEED>_FILE` the path of a file. The extension names a need, never a value and never where a user keeps it. The owner of an instance stores the secret and allows it; without that the code does not get it ([what a secret is](../concepts/secret.md)).

The method `decisions` gets an operation that signs a decision for the board of a team. It needs a key with the right to write, and it may use a login file.

## Starting state

The extension has a skill `decide` and nothing else. The author has no key; the owner of the wiki has one in `~/board-key.txt` and a login file in `~/board-login.json`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts extensions/decisions/operations
printf '# Decide\n\nCompare the options and recommend one.\n' > extensions/decisions/instructions/decide.md
printf 'b0ard-key-7Qx9' > ~/board-key.txt
printf '{"user": "wiki-bot", "token": "l0gin-42"}' > ~/board-login.json
-->

## Say what the code needs

<!-- file: extensions/decisions/contracts/decision.yaml -->
```yaml
required: [text]
properties: {text: The decision to send}
```

<!-- file: extensions/decisions/contracts/published.yaml -->
```yaml
required: [signature, login]
properties:
  signature: Signature of the text, for the board to check
  login: {type: boolean, description: Whether a login file was at hand}
```

<!-- file: extensions/decisions/operations/publish.py -->
```python
"""Sign a decision for the board of the team."""

import hashlib
import hmac
import json
import os
import sys

text = json.load(sys.stdin)["inputs"]["text"]
key = os.environ["FLOWKIT_SECRET_BOARD_KEY"]               # as: value, the text
login = os.environ.get("FLOWKIT_SECRET_BOARD_LOGIN_FILE")  # as: file, the absolute path
signature = hmac.new(key.encode(), text.encode(), hashlib.sha256).hexdigest()
json.dump({"result": {"signature": signature, "login": login is not None}}, sys.stdout)
```

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
    operations: [publish]

operations:
  publish:
    description: Sign a decision for the board of the team
    inputs: contracts/decision.yaml
    outputs: contracts/published.yaml
    handler: operations/publish.py
    secrets: [board-key]

secrets:
  board-key: {description: Key of the board with the right to write}
  board-login: {description: Login file of the board, as: file, required: false}
```

What you choose for each need:

- **`description`** is required. The owner reads it when asked to allow the secret, so say which key it is and what for.
- **`as`** is `value` by default: the variable holds the text. `file` puts the path of the stored file into it. Use `file` for what other programs read as a file: SSH keys, JSON, configurations.
- **`required`** is `true` by default: without the secret the code does not start. With `false` the variable is just absent.

The variable is the need in capitals with `-` turned into `_`. Name a need after its purpose (`board-key`), not after a service account of yours.

Every declared need must be used, and `validate` says so:

<!-- run: fails -->
```sh
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: invalid_manifest
  message: No operation or program lists the secret board-login under secrets.
...
```

List it under `secrets` of the operation too. List a need only where the code uses it, because the owner allows it for exactly those operations and programs.

<!-- run -->
```sh
sed -i 's/secrets: \[board-key\]/secrets: [board-key, board-login]/' extensions/decisions/extension.yaml
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit approve --path extensions/decisions
```

<!-- output -->
```
...
Let agents run the operations of this folder as programs on this computer, now and after any change in it:
...
    publish (operations/publish.py): Sign a decision for the board of the team Asks for secrets: board-key, board-login.

Type yes to go on: yes
...
```

Approving the code and allowing a secret are two separate consents of a person.

## Without the secret

<!-- run: fails -->
```sh
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id one
```

<!-- output -->
```
error:
  code: secret_missing
  message: 'choices needs the secret board-key for board-key, and no store has it. A person can store and allow it in a terminal with: flowkit set-secret board-key && flowkit allow-secret choices board-key If it is stored under another name, write that name under secrets in instance.yaml.'
...
```

The handler did not run. An agent that meets this error passes the command to the person and does not look for the key itself. `flowkit secrets choices` lists every need of an instance, whether it is stored and allowed, and the command for what is missing; it never shows a value.

## The owner gives it

The owner stores the secret and allows this instance to use it. Both commands are for a person ([giving a key to an extension](give-secret.md)); here the value comes from a file instead of being typed:

<!-- run -->
```sh
flowkit set-secret board-key --from-file ~/board-key.txt
flowkit allow-secret choices board-key
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id one
```

<!-- output -->
```
...
Give a secret to the code of an extension:
...
  need: board-key: Key of the board with the right to write
  secret: board-key
...
  given as: its text, in FLOWKIT_SECRET_BOARD_KEY
  operations that receive it:
    publish: Sign a decision for the board of the team

Type yes to go on: yes
...
signature: 118b402d256a9fa56de04ecbe4f569c347b9aeb9c47520758a25f83419ff24e5
login: false
```

The call ran, and the login file was absent without an error, because it is optional. A failed request is not recorded, so the same request id works now. An optional secret is absent both when nothing is stored and when the owner has not allowed it; the handler cannot tell these apart:

<!-- run -->
```sh
flowkit set-secret board-login --from-file ~/board-login.json
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id two
flowkit allow-secret choices board-login
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id three
```

<!-- output -->
```
...
replaced: false
signature: 118b402d256a9fa56de04ecbe4f569c347b9aeb9c47520758a25f83419ff24e5
login: false
Give a secret to the code of an extension:
...
  given as: the path of its file, in FLOWKIT_SECRET_BOARD_LOGIN_FILE
...
signature: 118b402d256a9fa56de04ecbe4f569c347b9aeb9c47520758a25f83419ff24e5
login: true
```

The goal is reached: the operation works with a key that neither the extension nor the agent has seen. An owner who keeps the key under another name writes that name under `secrets` in `instance.yaml`, without any change of your extension.

## What FlowKit hides, and what it does not

Suppose the handler returns the key by mistake:

<!-- run -->
```sh
sed -i 's/"login": login is not None}/"login": login is not None, "used": key}/' extensions/decisions/operations/publish.py
sed -i 's/^  login: .*/&\n  used: Only to see what FlowKit hides/' extensions/decisions/contracts/published.yaml
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id four
```

<!-- output -->
```
signature: 118b402d256a9fa56de04ecbe4f569c347b9aeb9c47520758a25f83419ff24e5
login: true
used: '[secret]'
```

FlowKit replaces the exact text of a secret in the answer and in the error text of an operation by `[secret]`. It does not see a part of it, another encoding, what the code writes into files, or what it sends away. So do not return, print or store a secret, and give it to another program through its input or a file, not as a command argument. The output of a program that a person runs is not filtered at all ([how code gets a secret](../contracts/secret-delivery.md)).

## Widening who gets a secret asks again

The owner agreed to hand `board-key` to `publish`. Add a second operation that lists the same need:

<!-- run: fails -->
```sh
sed -i 's/^secrets:/  check:\n    description: Ask the board whether it is reachable\n    inputs: contracts\/decision.yaml\n    outputs: contracts\/published.yaml\n    handler: operations\/publish.py\n    secrets: [board-key]\n\n&/' extensions/decisions/extension.yaml
flowkit call choices publish '{text: "Берём Cyclone DDS"}' --request-id five
```

<!-- output -->
```
error:
  code: secret_not_granted
  message: 'A person has not allowed choices to use the secret board-key for board-key. What was allowed before had another name, store, extension or list of operations and programs. They can do it in a terminal with: flowkit allow-secret choices board-key'
...
```

Even `publish`, which did not change, stops until the person allows the new list. A new version with the same list needs no new answer ([how long the permission holds](../contracts/secret-grants.md)). So tell your users when a version hands a secret to more code.

## Where there is no secret

- A call through `ext:` has no instance, so no owner could allow anything. An optional secret is absent there, and a required one refuses the call:

<!-- run: fails -->
```sh
flowkit call ext:decisions publish '{text: "Берём Cyclone DDS"}' --request-id six
```

<!-- output -->
```
error:
  code: secret_not_granted
  message: publish needs the secret board-key, which only an instance can have. Connect one of decisions and call the operation there.
...
```

- The operation named under `migrate` cannot use secrets; the manifest is refused.
- A [program](write-program.md) lists its needs in the same way and finds them in the same variables.
- Two needs may not end in the same variable:

<!-- run: fails -->
```sh
sed -i 's/  board-key: {.*/&\n  board_key: {description: Another key}/; s/secrets: \[board-key, board-login\]/secrets: [board-key, board_key, board-login]/' extensions/decisions/extension.yaml
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: invalid_manifest
  message: The secrets board-key and board_key would share one environment variable. Rename one.
...
```

The smallest working extension with a secret is `examples/extensions/signature` of the FlowKit repository.
