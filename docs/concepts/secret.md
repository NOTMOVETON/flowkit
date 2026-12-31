# What is a secret, and who gets to see it?

A secret is a file with a name: an API key, a password, an SSH key, a login file. FlowKit hands it only to the code of an extension that a person has allowed to use it. (One exception: if you set up an external search service and name a secret as its key, that service gets it.) An agent sees which secrets are needed, what for, under which names and whether they are set, never what is in them.

## Where secrets lie

| Folder | For |
|---|---|
| `.secrets/` in the root of the project | this project |
| `~/.config/flowkit/secrets/` | all your projects |

A name is the path of the file in its folder, such as `signing-key` or `glab/config.yml`. The project is looked in first. If you already have a `.secrets/` folder, FlowKit uses it as it is, whether git follows it or not; if FlowKit creates it, it also adds it to `.gitignore`. Nothing in it becomes a note, is searched or is shown to an agent.

## Three say yes before code gets a key

1. The **extension** declares a need and which of its operations and programs use it.
2. The **instance** names the secret for the need in `instance.yaml`; without that the name of the need is used.
3. A **person** allows it with `flowkit allow-secret`, after being shown what the code is and what it receives.

Having the file is therefore not enough, and neither is naming it.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/signature
flowkit connect signature mail
printf 'k-123\n' > ~/key
flowkit set-secret signing-key --from-file ~/key
flowkit secrets mail
```

<!-- output -->
```
...
- instance: mail
  need: signing-key
  description: The key that the service gave for checking signatures
...
  store: project
  granted: false
  operations:
  - sign
  problem: not_granted
  command: flowkit allow-secret mail signing-key
```

The key is stored and the operation still cannot have it:

<!-- run: fails -->
```sh
flowkit call mail sign '{text: "Привет"}' --request-id первый
```

<!-- output -->
```
error:
  code: secret_not_granted
...
```

After a person allows it, the operation gets the key and returns a signature made with it. The caller sees the signature, not the key:

<!-- run -->
```sh
flowkit allow-secret mail signing-key
flowkit call mail sign '{text: "Привет"}' --request-id второй
```

<!-- output -->
```
...
granted: true
signature: <digest>
```

The permission holds on this machine as long as the terms a person agreed to stay the same; see [secret grants](../contracts/secret-grants.md). Keys reach code through variables of its environment, and FlowKit replaces a delivered value in what an operation answers with `[secret]`; the rules are in [secret delivery](../contracts/secret-delivery.md).

## Where the line is

A key kept under `.secrets/` is a secret. The same key written into `instance.yaml`, a note or the state is ordinary text: it goes into git, search finds notes and agents read all three. Put the name there, never the value.

Another program may need the file itself, as `ssh -i` does. `flowkit secrets --path <name>` gives the absolute path and nothing of the content. From there on FlowKit protects nothing: that program reads the file, and so can any process that runs as your user, an agent's shell included. That agents do not open secret files is an [instruction](who-decides.md) they follow, not a lock. What exactly is outside the protection is in [secret delivery](../contracts/secret-delivery.md).

Keeping secrets is a job of the kernel, not of an extension: several methods may need one key, two instances of one method may need two accounts, and an extension is handed only the keys it declares and a person allowed. The steps are in [give a key to an extension](../scenarios/give-secret.md).
