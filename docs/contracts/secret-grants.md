# How long does the permission to use a secret hold?

A permission given with `flowkit allow-secret` holds without a time limit, as long as four things stay as the person saw them: the name of the secret, the store it lies in, the extension, and the list of operations and programs that get it. When one of them changes, the code no longer gets the secret, until a person allows it again. New content of the secret or a new version of the extension with the same lists does not end it.

Where the files lie and who may write them is in [Where are secrets kept?](secret-stores.md), how the code receives one in [How does code get a secret, and what does FlowKit hide?](secret-delivery.md).

## Three parties, three names

Three decisions meet, and each has its own place:

| Who | Decides | Where |
|---|---|---|
| The author of the extension | What the code needs, under which name, for which operations and programs | `secrets` in `extension.yaml`: the **need** |
| The project | Which secret serves this need in this instance | `secrets: {<need>: <name>}` in `instance.yaml`: the **binding**. Without an entry the name of the need is the name of the secret |
| The person at this computer | That this code may really have this secret | `flowkit allow-secret <instance> <need>`: the **grant** |

The binding is ordinary configuration. An agent may write it, it goes into git, and it gives access to nothing. The grant is stored for this user on this computer, outside the project, so a clone or a pull never brings one along.

A wrong binding is a mistake in the configuration and [disables the instance](broken-instances.md): `invalid_instance` for a need that the extension does not declare, `invalid_path` for a value that is no name of a secret.

## The states of a need

The example extension `signature` signs a text with a key of a service. Right after connecting it lacks its key:

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/signature
flowkit connect core robotics --description "Робототехника"
flowkit connect signature robotics/bot
printf 'made-up-key' > ~/key.txt
printf 'another-made-up-key' > ~/new-key.txt
-->

<!-- run -->
```sh
flowkit secrets robotics.bot
```

<!-- output -->
```
needs:
- instance: robotics.bot
  need: signing-key
  description: The key that the service gave for checking signatures
  as: value
  required: true
  secret: signing-key
  store: missing
  granted: false
  operations:
  - sign
  problem: unbound
  command: flowkit set-secret signing-key && flowkit allow-secret robotics.bot signing-key
```

| Field | Meaning |
|---|---|
| `instance`, `need`, `description` | What needs it, and what for, in the words of the author |
| `as` | `value`: the code gets the text; `file`: it gets the path |
| `required` | Whether the code fails without it |
| `secret` | The name that is looked up: that of the binding or of the need |
| `store` | `project`, `user`, or `missing` when neither has the file |
| `granted` | Whether the code would get it now |
| `operations`, `programs` | Who gets it. `programs` is absent when there are none |
| `problem`, `command`, `message` | What is missing and what a person has to run; absent when everything is ready |

| `problem` | State | What to do |
|---|---|---|
| `unbound` | No file, and `instance.yaml` names none | Store the secret under the name of the need, or bind the need to one that exists |
| `missing` | `instance.yaml` names a secret that no store has | Store it, or correct the name |
| `not_granted` | The file is there, and nobody has allowed it under these terms | `allow-secret` |
| `invalid` | The secret cannot be handed over: a link leads out of the store, the store is no real folder, or the code gets the text and the file is empty, no text or larger than 64 KiB. `message` says which | What `message` says; for the content, store it again with `command` |

A need without a `problem` is ready. The content of a secret that is given as a `file` is not looked at, and whether the service accepts a key shows only its use. `allow-secret` may be given before the content is right, because the permission does not depend on it.

`flowkit status` and `flowkit problems` list the same under `secrets`, but only what somebody misses: every required need that is not ready, and an optional one when somebody has begun to set it up, by a binding, a file or a damaged store.

## Giving the permission

<!-- run -->
```sh
flowkit set-secret signing-key --from-file ~/key.txt > /dev/null
flowkit allow-secret robotics.bot signing-key
```

<!-- output -->
```
Give a secret to the code of an extension:
  project: /home/you/wiki
  instance: robotics.bot (robotics/bot)
  extension: signature@1.0.0
  description: Sign a text with a key, so that a service which has the same key can check where it came from
  digest: 9b71d3c71d8ab8551b1c05ecb26616b5d55b8d6ada73a4f494672bbc20556780
  need: signing-key: The key that the service gave for checking signatures
  secret: signing-key
  store: project (/home/you/wiki/.secrets/signing-key)
  given as: its text, in FLOWKIT_SECRET_SIGNING_KEY
  operations that receive it:
    sign: Return the HMAC-SHA256 signature of a text

Type yes to go on: yes
instance: robotics.bot
need: signing-key
secret: signing-key
store: project
operations:
- sign
granted: true
```

The question shows everything that the permission depends on, with the description of each operation, and "programs that receive it" when there are any. For a [working folder](../concepts/working-mode.md) it adds a line that the code may change at any time.

The file has to be there: `allow-secret` for a missing secret gives `secret_missing`, since the store is a part of the permission. A need that the extension does not have gives `unknown_secret` with the `known` ones.

This permission is **not** the approval of the code. Both are needed: `approve` says that the code may run at all, `allow-secret` that it gets this secret. A person who allows a secret should trust the code with it, because the code can do with it whatever it likes.

## What ends it, and what does not

| Change | Permission |
|---|---|
| New content of the secret, `set-secret` again | Holds |
| A new version of the extension with the same operations and programs for this need | Holds; the new code needs its own approval |
| The instance is disconnected and connected again in the same folder with the same extension | Holds |
| The address of the instance changes, its folder does not | Holds |
| Another name in `instance.yaml` | Ended |
| A file of the same name appears in the store of the project, and the one of the user was allowed | Ended |
| A version, or an edit of a working folder, that gives the need to one operation or program more or fewer | Ended |
| Another extension in the same folder | Ended |
| A change between the installed version and a working folder, or between two working folders | Ended |
| The folder of the instance is moved within the project | Ended: the permission belongs to the folder |
| The project is copied, cloned or moved to another folder | There is none for the new place |
| The folder of the project is made anew at the same path, for example from a backup | Ended, together with the approval of the project: it is another folder to the system |

FlowKit compares each time the code is about to start, so there is no moment at which a changed extension still gets the secret. Nobody is told at the moment of the change; the next call is refused, and `status` lists the need.

<!-- run: fails -->
```sh
printf 'secrets: {signing-key: bot/service}\n' >> robotics/bot/instance.yaml
flowkit set-secret bot/service --from-file ~/new-key.txt > /dev/null
flowkit call robotics.bot sign '{text: "Оплачено"}' --request-id first
```

<!-- output -->
```
error:
  code: secret_not_granted
  message: 'A person has not allowed robotics.bot to use the secret bot/service for signing-key. What was allowed before had another name, store, extension or list of operations and programs. They can do it in a terminal with: flowkit allow-secret robotics.bot signing-key'
  details:
    instance: robotics.bot
    need: signing-key
    secret: bot/service
    command: flowkit allow-secret robotics.bot signing-key
```

**If the old terms come back, the permission holds again**, as long as nothing else was allowed for this need in between: the person agreed to exactly these terms. FlowKit keeps one set of terms for each need, so a new `allow-secret` replaces the earlier one.

<!-- run -->
```sh
sed -i '/^secrets:/d' robotics/bot/instance.yaml
flowkit call robotics.bot sign '{text: "Оплачено"}' --request-id first
```

<!-- output -->
```
signature: 88a65ab1ef9168761fe41184a7cceb643460bc19f8ab8036deea06734aa06432
```

## Taking it back

<!-- run -->
```sh
flowkit revoke-secret robotics.bot signing-key
```

<!-- output -->
```
Stop giving a secret to the code of an extension:
  project: /home/you/wiki
  instance: robotics.bot (robotics/bot)
  need: signing-key

Type yes to go on: yes
instance: robotics.bot
need: signing-key
granted: false
changed: true
```

`changed: false` says that nothing was allowed. The command also works for an instance that is broken, so a permission can always be withdrawn. It does not work for an instance that is not connected any more; connect the folder again first, or delete the secret itself.

Withdrawing concerns the next start of code. A program that is running keeps what it has got, and a key that was seen once is best replaced at the service that issued it.

To withdraw more at once: `unapprove` stops all code of an extension ([What must a person approve, and how long does it hold?](approvals.md)), and removing the file of the secret takes it from everybody.
