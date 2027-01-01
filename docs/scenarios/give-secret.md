# How do I give a key to an extension?

Two commands in your own terminal: `flowkit set-secret <name>` stores the value on your machine, and `flowkit allow-secret <instance> <need>` lets the code of that instance have it. `flowkit secrets` shows what each instance needs and prints the commands. FlowKit hands the value to the code you allowed and never to an agent, and no agent can run either of the two commands.

You are the owner. You want an agent to sign messages for a service that gave you a key. The example extension `signature` declares a need `signing-key` and has one operation, `sign`, that receives it.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/signature
flowkit connect signature signature
-->

## See what is needed

<!-- run -->
```sh
cd ~/wiki
flowkit secrets signature
```

<!-- output -->
```
needs:
- instance: signature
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
  command: flowkit set-secret signing-key && flowkit allow-secret signature signing-key
```

A need is what the extension asks for, under its own name. A secret is what you store, under a name that is by default the name of the need: [needs, names and stores](../concepts/secret.md). An agent that calls the operation now gets `secret_missing` with the same command in the message, and passes it on to you:

<!-- run: fails -->
```sh
flowkit call signature sign '{text: "Оплачено"}' --request-id first
```

<!-- output -->
```
error:
  code: secret_missing
  message: 'signature needs the secret signing-key for signing-key, and no store has it. A person can store and allow it in a terminal with: flowkit set-secret signing-key && flowkit allow-secret signature signing-key If it is stored under another name, write that name under secrets in instance.yaml.'
...
```

## Store the value

In your terminal:

```sh
flowkit set-secret signing-key
```

After your `yes` it asks `Value of signing-key:` and does not show what you type. A key of several lines is copied from a file with `--from-file <path>`, which is also what this example does:

<!-- run -->
```sh
printf 'made-up-key\n' > ~/key
flowkit set-secret signing-key --from-file ~/key
```

<!-- output -->
```
Store a secret:
  secret: signing-key
  store: project, for this project
  file: /home/you/wiki/.secrets/signing-key
  content: the file /home/you/key

Type yes to go on: yes
secret: signing-key
store: project
path: /home/you/wiki/.secrets/signing-key
replaced: false
```

The secret now lies in `.secrets/` of the project, a folder and a file that only your user can read. When FlowKit creates the folder it also adds `.secrets/` to `.gitignore`; a folder that was there before is left as it is, so check yourself that git ignores it. With `--user` the secret is stored for all your projects instead. An empty value is refused with `invalid_value`, and a value passed to a program as text may be at most 64 KiB of UTF-8. [Where secrets lie](../contracts/secret-stores.md) has the rest.

## Allow the code to have it

Stored is not allowed. Until you allow it the same call ends with `secret_not_granted`.

<!-- run -->
```sh
flowkit allow-secret signature signing-key
```

<!-- output -->
```
Give a secret to the code of an extension:
  project: /home/you/wiki
  instance: signature (signature)
  extension: signature@1.0.0
  description: Sign a text with a key, so that a service which has the same key can check where it came from
  digest: <digest>
  need: signing-key: The key that the service gave for checking signatures
  secret: signing-key
  store: project (/home/you/wiki/.secrets/signing-key)
  given as: its text, in FLOWKIT_SECRET_SIGNING_KEY
  operations that receive it:
    sign: Return the HMAC-SHA256 signature of a text

Type yes to go on: yes
instance: signature
need: signing-key
secret: signing-key
store: project
operations:
- sign
granted: true
```

## Check the result

<!-- run -->
```sh
flowkit call signature sign '{text: "Оплачено"}' --request-id first
flowkit secrets signature
```

<!-- output -->
```
signature: <digest>
needs:
- instance: signature
  need: signing-key
  description: The key that the service gave for checking signatures
  as: value
  required: true
  secret: signing-key
  store: project
  granted: true
  operations:
  - sign
```

The goal is reached: `granted: true`, no `problem`, and the operation answers. Only the program of the operations and programs listed in the question gets the key, at each start.

## Another name, or two accounts

When your secret has another name, or two instances use different accounts, write the name into `instance.yaml` of the instance. An agent may do that; it allows nothing by itself.

<!-- run -->
```sh
printf 'second-account-key\n' > ~/key2
flowkit set-secret service/second-account --from-file ~/key2 --user
flowkit connect signature signature-2
printf 'secrets: {signing-key: service/second-account}\n' >> signature-2/instance.yaml
flowkit allow-secret signature-2 signing-key
flowkit secrets signature-2
```

<!-- output -->
```
...
needs:
- instance: signature-2
  need: signing-key
  description: The key that the service gave for checking signatures
  as: value
  required: true
  secret: service/second-account
  store: user
  granted: true
  operations:
  - sign
```

Each instance is allowed on its own. A permission for `signature` gives nothing to `signature-2`.

## When you are asked again

A new value under the same name needs no new permission, and neither does a new version of the extension that hands the secret to the same operations and programs. You are asked again when the name, the store it is found in, the extension, or that list changes.

The store is part of it on purpose. Here a secret of the project appears under the name of your user secret, and a project is searched first:

<!-- run: fails -->
```sh
printf 'project-copy\n' > ~/key3
flowkit set-secret service/second-account --from-file ~/key3
flowkit call signature-2 sign '{text: "Оплачено"}' --request-id second
```

<!-- output -->
```
...
error:
  code: secret_not_granted
  message: 'A person has not allowed signature-2 to use the secret service/second-account for signing-key. What was allowed before had another name, store, extension or list of operations and programs. They can do it in a terminal with: flowkit allow-secret signature-2 signing-key'
...
```

The code got neither value. Run `allow-secret` again if the project's secret is the one you mean, or delete the file under `.secrets/`; your earlier permission then applies again.

## Take it back

<!-- run -->
```sh
flowkit revoke-secret signature signing-key
```

<!-- output -->
```
Stop giving a secret to the code of an extension:
  project: /home/you/wiki
  instance: signature (signature)
  need: signing-key

Type yes to go on: yes
instance: signature
need: signing-key
granted: false
changed: true
```

The secret stays stored; delete its file to remove it.

## A key for another program

For a program that reads a key from a file, such as `ssh`, an agent asks for the path and never for the content:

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

It then runs `ssh -i <path> …`. This needs no `allow-secret`: that command is about code of extensions.

## What this does not protect from

FlowKit replaces the exact text of a secret in the answer of an operation by `[secret]`. It cannot stop code that you allowed from writing the secret into a file or sending it away, and every program that runs with your rights, the shell of an agent too, can read the files under `.secrets/`. The rule that agents do not open them is an instruction to the agent, not a lock. Allow a secret only to code you trust.

What `flowkit secrets` reports under `problem`:

| Problem | Meaning | What to do |
|---|---|---|
| `unbound` | no store has a secret with the name of the need | the two commands under `command`, or write the name of a stored secret under `secrets` in `instance.yaml` |
| `missing` | `instance.yaml` names a secret that no store has | the two commands under `command` |
| `invalid` | the secret is a link that leads out of its store, the store is no real folder, or a value is empty, no text or larger than 64 KiB | what `message` says: put the file itself there, or store the value again with `command` |
| `not_granted` | stored, and not allowed for these terms | `allow-secret <instance> <need>` |

FlowKit looks at a value only to tell whether it can be handed over. That the service does not accept the key shows when it is used.

Which code gets a permission and how it is kept: [secret permissions](../contracts/secret-grants.md). How the value reaches the program: [secret delivery](../contracts/secret-delivery.md). Arguments: [`set-secret`](../reference/commands/secrets.md#set-secret), [`allow-secret`](../reference/commands/secrets.md#allow-secret), [`secrets`](../reference/commands/secrets.md#secrets).
