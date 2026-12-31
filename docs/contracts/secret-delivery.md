# How does code get a secret, and what does FlowKit hide?

FlowKit puts a secret into the environment of the one process that needs it: the operation or the program for which the extension declares the need and a person allowed it. The variable is `FLOWKIT_SECRET_<NEED>` with the text, or `FLOWKIT_SECRET_<NEED>_FILE` with the path of the file. In everything that an operation returns, FlowKit replaces the secret with `[secret]` before it checks, stores or shows the answer. It does not control what the code itself does with the secret.

When code may have a secret is in [How long does the permission to use a secret hold?](secret-grants.md); how to use one in an extension in [How does an extension get a key?](../scenarios/use-secret-in-extension.md).

## What the process receives

The author chooses the form for each need in `extension.yaml`:

| `as` | Variable for the need `signing-key` | Content |
|---|---|---|
| `value`, the default | `FLOWKIT_SECRET_SIGNING_KEY` | The text of the file, without space around it |
| `file` | `FLOWKIT_SECRET_SIGNING_KEY_FILE` | The absolute path of the file, with links followed |

The name of the need is written in capitals, with `_` for `-`. It is the name of the **need**, not that of the secret, so the code is the same whatever the owner called the file. Two needs of one extension that would give the same variable are refused when the manifest is read.

- The process gets the needs that its own declaration lists under `secrets`, not all needs of the extension.
- An operation gets nothing else in its environment ([What does an operation receive](operation-call.md)). A program gets the environment of the person, without any `FLOWKIT_SECRET_…` that was set there before ([What does flowkit run guarantee](programs.md)).
- Nothing is written to a file, a command line, the state or a log of FlowKit.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/signature
flowkit connect core robotics --description "Робототехника"
flowkit connect signature robotics/bot
printf 'made-up-key' > ~/key.txt
flowkit set-secret signing-key --from-file ~/key.txt
flowkit allow-secret robotics.bot signing-key
-->

The operation `sign` of the example extension `signature` reads its key from the environment and returns only the signature:

```python
key = os.environ["FLOWKIT_SECRET_SIGNING_KEY"]
```

<!-- run -->
```sh
flowkit call robotics.bot sign '{text: "Оплачено"}' --request-id first
```

<!-- output -->
```
signature: 88a65ab1ef9168761fe41184a7cceb643460bc19f8ab8036deea06734aa06432
```

The agent that called it never had the key and has no way to ask FlowKit for it.

## The limits of a value

A secret that is given as `value` has to be UTF-8 text of 1 byte to 64 KiB, not only spaces, and without a zero byte. Otherwise the call is refused with `invalid_secret`. A key in a binary format or a large file must be declared as `file`; its content is not checked then, and only the path is given.

## When a secret is not available

FlowKit checks all needs **before** the process starts.

| Situation | Required need | Optional need |
|---|---|---|
| No store has it | `secret_missing` | The variable is absent |
| Nobody allowed it under these terms | `secret_not_granted` | The variable is absent |
| The store or the content cannot be used | `invalid_secret` | The variable is absent |

Each error names the instance or the secret and, where a command helps, the `command` for the person. It never contains a part of the content. When several required needs fail, the code is that of the first, and `problems` holds all of them, so that the owner can settle them at once.

An optional need that is missing raises no error, even if its owner believed it to be set up. An operation that uses one should say in its result that it worked without, and `flowkit secrets` shows why.

Nothing has run after such an error, and the request leaves no receipt: the same `--request-id` works once the secret is there. The other way round, a **repetition** of a request that succeeded returns the stored answer and needs no secret any more.

The same holds for operations that a [change rule](change-rules.md) starts; the error stands in the effect of the change then, and the next check tries again. A call through `ext:<extension>` has no instance and thereby no grant: an operation with a required need gives `secret_not_granted`, an optional need is absent. The operation `migrate` of an upgrade cannot have needs at all.

## What is hidden in an answer

The text of each delivered secret is replaced with `[secret]` in

- `result`, `state` and `files` of the answer: in texts, in names of fields, and in numbers that are written like the secret;
- the end of standard error that an error shows.

This happens before the answer is checked against its contract, stored, or given to anybody. In the next example the author of an extension left a debugging line in an operation, which then failed:

<!-- setup
mkdir -p leaky/operations
cat > leaky/extension.yaml <<'Y'
format: 2
id: leaky
version: 1.0.0
description: Отправить сообщение в чат
skills:
  report: {description: Сообщить о результате, instructions: report.md, operations: [send]}
operations:
  send:
    description: Отправить сообщение
    inputs: message.yaml
    outputs: sent.yaml
    handler: operations/send.py
    secrets: [bot-token]
secrets:
  bot-token: {description: Токен бота}
Y
echo "Отправь сообщение." > leaky/report.md
echo 'properties: {text: {type: string}}' > leaky/message.yaml
echo 'properties: {sent: {type: boolean}}' > leaky/sent.yaml
cat > leaky/operations/send.py <<'P'
import os
import sys

token = os.environ["FLOWKIT_SECRET_BOT_TOKEN"]
sys.exit(f"POST https://chat.example.org/{token}/send: 403")
P
flowkit connect ./leaky robotics/chat
flowkit approve --path ./leaky
printf '1234-made-up' > ~/token.txt
flowkit set-secret bot-token --from-file ~/token.txt
flowkit allow-secret robotics.chat bot-token
-->

<!-- run: fails -->
```sh
tail -n 2 leaky/operations/send.py
flowkit call robotics.chat send '{text: "Готово"}' --request-id message
```

<!-- output -->
```
token = os.environ["FLOWKIT_SECRET_BOT_TOKEN"]
sys.exit(f"POST https://chat.example.org/{token}/send: 403")
error:
  code: handler_failed
  message: The operation ended with the exit code 1.
  details:
    exit_code: 1
    stderr: 'POST https://chat.example.org/[secret]/send: 403'
```

FlowKit looks for the **whole** text of the secret, in four forms: as it is, as it is written inside JSON with and without escaped letters, and as Python shows it in a trace. For a secret given as `file` it is the whole text of the file without space around it, if that is UTF-8 of at most 1 MiB. When several secrets overlap, the longest is replaced first. If the operation was stopped for its time or for too much output, its standard error may end in the middle of a secret; that beginning is replaced too.

In the returned `state`, a text that stood in the state the operation was **given** stays as it is, even if it looks like the secret. In `result` it is replaced. Otherwise a short secret such as `1234` would damage data that was there before. It follows that a secret that somebody wrote into the state by hand is not hidden.

## What this does not protect from

Masking catches the accident: a trace, a debugging line, an answer of a service that repeats the token. It does not stop code that wants to give a secret away. Not hidden are

- a part of the secret, or one line of a key file with several lines;
- another encoding: Base64, percent encoding, a hash, upper case;
- what the code writes into a file, sends over the network, or passes to another program on its command line;
- **the output of a program** started with `flowkit run`: it goes straight to the terminal of the person;
- anything outside FlowKit: every process of the same user can read the file of the secret, and on many systems the environment of a running process as well.

So the protection has three layers of different strength. That agents do not see a secret by accident is enforced by FlowKit. That code does not misuse it rests on the person who read the code before `approve` and `allow-secret`. That an agent does not open the file rests on a rule in the texts of Core. If the first has failed and a key appeared somewhere, replace the key at its service; deleting the text is not enough.
