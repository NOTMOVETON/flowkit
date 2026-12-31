# When may the text of a note leave the machine?

Search sends texts to an external service only if three things are true at once: `search.semantic` is `http`, a person on this machine has set `search.external` to `true`, and the project does not forbid it. By default search works on this machine and `search.external` is `false`. FlowKit never turns to the service by itself, for example because a local model is missing. Other commands of FlowKit do not send texts of notes anywhere.

This is about what FlowKit does. Whatever an agent reads through FlowKit goes to the provider of the agent, as with any file it opens; no setting here changes that.

## The three conditions

| Condition | Who decides | Where |
|---|---|---|
| `search.semantic: http` | The user, or the project for itself | [`config.yaml`](config-yaml.md) of the user, or `search` in [`flowkit.yaml`](flowkit-yaml.md) |
| `search.external: true` | Only a person, for all their projects | `config.yaml` of the user, with `flowkit config` in a terminal |
| No `search: {external: false}` | The project | `flowkit.yaml` |

The question that a person answers names the service:

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
printf '# Захват\n\nСила считается по току мотора.\n' > robotics/grip.md
flowkit register robotics grip.md
flowkit config search.http.url https://embeddings.example/v1/embeddings
flowkit config search.http.model small
-->

<!-- run -->
```sh
flowkit config search.external true
```

<!-- output -->
```
Allow search to send the text of your notes, and what is searched for, to an external service:
  service: https://embeddings.example/v1/embeddings
  when: you or a project choose the remote service with search.semantic: http
  setting: search.external

Type yes to go on: yes
key: search.external
value: true
```

As long as this is `true`, every later change of a search setting repeats the warning, so another address cannot be slipped in unseen.

**The permission is for the user, not for one project.** A project whose `flowkit.yaml` has `semantic: http` then sends its texts to the service without a new question. Whoever wants this for one project only sets `external: false` in the others.

## A project can forbid, never permit

<!-- run -->
```sh
printf 'search: {semantic: http, external: false}\n' >> flowkit.yaml
flowkit search robotics "сила" | sed -n '/^methods/,$p'
```

<!-- output -->
```
methods:
- lexical
unavailable:
- method: semantic
  code: external_not_allowed
  message: 'Note texts may not be sent to an external service: a person must set search.external to true, and the project must not forbid it.'
  enable: flowkit config search.external true
```

The search was done by words, and nothing was sent. The command under `enable` does not help here, because it is the project that forbids.

The opposite is refused as soon as the file is read. Otherwise a cloned project could send the notes of its reader away:

<!-- run: fails -->
```sh
sed -i 's/external: false/external: true/' flowkit.yaml
flowkit search robotics "сила"
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'search/external: False was expected'
  details:
    label: search
    pointer: /external
    constraint: const
```

Under `search` a project can set `semantic`, `model` and `external: false`. The address, the key and the number of threads are only in the settings of the user, so a project can neither redirect the texts nor obtain the key.

## What is sent, and to whom

The receiver is the address in `search.http.url`, an endpoint compatible with `/embeddings` of OpenAI, over `http` or `https`. OpenRouter is one that has been tried. FlowKit does not insist on `https`, because the service may run on the same machine; for any other address `http` sends texts and key unencrypted.

| When | What |
|---|---|
| Every search by meaning | The query and all formulations from `--also` |
| A search, for parts without a vector | Parts of notes in the searched instances, as many as [two seconds allow](search-index.md) |
| `flowkit index sync` or `rebuild` | The parts without a vector of **all** instances and of closed works |

A part consists of the title of the note, the headings above it, the `about` and the text. One request has up to 64 of them, the name of the model, and the key in the header `Authorization`. The request names neither the project nor the path or id of a note, but a title or text may tell as much.

Not sent are files that are not registered, edits nobody has registered, and files that [search skips](search-index.md). There is no way to leave out single notes or instances: what is registered in a project that uses the service is sent. A [secret](../concepts/secret.md) that somebody wrote into the text of a note is sent with it.

A redirect by the service is not followed. It counts as a failure, so neither texts nor the key reach an address that nobody has entered.

## Which key is used

The first of these that has a value:

1. The environment variable named in `search.http.key_env`.
2. The secret named in `search.http.key_secret`, looked for in the store of the user first and then in that of the project. This way a project cannot replace the key of the user.
3. `search.http.key`, the key itself in `config.yaml`. `flowkit config` shows it as `(hidden)`.

A service without a key needs none of them. If a variable is named and none of the three gives a key, or if a named secret is missing when its turn comes, nothing is sent and the code is `embedding_not_configured`. So a missing secret is an error even with a `search.http.key`; remove its name to use that key. The key never stands in an error or an answer.

## It is never a fallback

| Situation | What happens |
|---|---|
| The local model is missing or broken, and the service is set up and permitted | Search by words. The service is not asked while `search.semantic` is `local` |
| The service does not answer, refuses the key or gives nonsense | Search by words, `embedding_failed` with the host and the model under `unavailable`. No local model is used instead |
| The permission is missing | Search by words, `external_not_allowed` |
| Address or model is missing | Search by words, `embedding_not_configured` |

One request may take up to 60 seconds before it counts as failed, and an answer may have up to 64 MiB. A failed search by meaning can be repeated as it is. Texts of a request that failed may have reached the service all the same.

## Withdrawing the permission

<!-- run -->
```sh
sed -i '/^search:/d' flowkit.yaml
flowkit config search.external false
```

<!-- output -->
```
Stop search from sending the text of your notes to a remote service:
  setting: search.external

Type yes to go on: yes
key: search.external
value: false
```

From the next command on nothing is sent. What the service has received stays with it; FlowKit cannot call it back. A long `index sync` that is already running has read the settings at its start and must be stopped with Ctrl+C.

## When FlowKit uses the network at all

| Command | For what |
|---|---|
| `search`, `index` with `search.semantic: http` | As described above |
| `fetch-model` | [Downloads a model](search-models.md); sends no text |
| `install`, `sync`, `upgrade` with a source `git+…` | [Fetches an extension](installing-extensions.md) with the git of the system |

All other commands work without a network. This promise does not cover the code of extensions: an [operation](operation-call.md) or a [program](programs.md) may use the network and may send what it can read. That is why a person [approves this code](approvals.md) before it runs.

## How to detect a violation

`flowkit config` shows the settings of the user, `flowkit index status` which embedder is in use: an `embedder` that begins with `http:` means the service. Without the three conditions a search must work the same with the network cable pulled out. It would be a violation if a connection to the service was opened while `search.semantic` is `local` or `off`, if a file of a project brought about a sending that no person on this machine had permitted, or if texts went to another address than `search.http.url`.
