# How do I search by meaning with an external service?

Point FlowKit at a service with an OpenAI-compatible `/embeddings` address with `flowkit config`, store its key, and allow sending with `flowkit config search.external true`. From then on the text of your notes and what is searched for are sent to that service. All of this is done by you in a terminal; no agent can switch it on, and no project can.

You are the owner. You want search by meaning and prefer not to [run a model on your machine](search-by-meaning.md). You accept that your notes leave the machine: [when the text of a note may leave it](../contracts/note-texts-leaving.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
printf '# Задержка контура\n\nЗадержка контура управления не больше 5 мс.\n' > robotics/latency.md
flowkit register robotics latency.md
-->

## Install the packages

The service computes the vectors, and FlowKit still keeps and compares them here, for which it needs NumPy. The basic installation does not have it, so install the program with the search packages:

```sh
~/flowkit/scripts/install.sh --force --semantic
```

Without them the search reports `semantic_not_installed` for the service too. No model is downloaded.

## Name the service

<!-- run -->
```sh
cd ~/wiki
flowkit config search.semantic http
flowkit config search.http.url https://openrouter.ai/api/v1/embeddings
flowkit config search.http.model openai/text-embedding-3-small
```

<!-- output -->
```
...
  setting: search.http.model
  now: not set
  new: openai/text-embedding-3-small

Type yes to go on: yes
key: search.http.model
value: openai/text-embedding-3-small
unavailable:
- method: semantic
  available: false
  code: external_not_allowed
  message: 'Note texts may not be sent to an external service: a person must set search.external to true.'
  enable: flowkit config search.external true
```

The address and the model are the service's own; OpenRouter, for example, writes the provider in front of the model. Settings are yours and apply to all your projects; they are not written into any project. Nothing has been sent yet: until you allow it, search goes by words only and says why.

<!-- run -->
```sh
flowkit search robotics "задержка контура"
```

<!-- output -->
```
...
methods:
- lexical
unavailable:
- method: semantic
  code: external_not_allowed
...
```

## Store the key and allow sending

```sh
flowkit set-secret openrouter-api-key --user
flowkit config search.http.key_secret openrouter-api-key
flowkit config search.external true
flowkit index sync
```

`set-secret` asks for the key without showing it. `--user` keeps it in your own folder for all projects, and FlowKit looks there first, so that a project cannot put its own account in the place of yours. It needs no `allow-secret`. Instead of a stored secret, `search.http.key_env` can name an environment variable; a variable that is set wins over `key_secret`. A service that needs no key gets none: leave both settings out. A key that is named and not there is an error: [which key is used](../contracts/note-texts-leaving.md).

`flowkit config search.external true` asks in these words, naming the service:

```
Allow search to send the text of your notes, and what is searched for, to an external service:
  service: https://openrouter.ai/api/v1/embeddings
  when: you or a project choose the remote service with search.semantic: http
  setting: search.external
```

After your `yes`, `flowkit index sync` sends the notes of the whole project, not only those of `robotics`. These commands were not run against a real service for this note.

## Check the result

`flowkit index` shows `semantic` as `available: true` with an `embedder` that names your address and model, and `index sync` reports `embedded_chunks` equal to `chunks`. A run against a stand-in service on the same machine printed for two notes:

```
...
  semantic:
    available: true
...
    embedded_chunks: 2
    embedded_now: 2
```

and `search` then listed `semantic` under `found_by` of the hits and under `methods`. The goal is reached when a question in other words than the note finds it.

Parts are sent in batches of at most 64, and only new and changed parts are sent. When you change `search.http.url` or `search.http.model`, the vectors of every note are computed and paid for again; the answer of `config` shows them under `waiting`.

## A project that forbids it

Your permission holds for all your projects. A project whose notes must stay at home says so in its `flowkit.yaml`, whatever your settings are:

```yaml
search: {external: false}
```

In that project search answers `external_not_allowed` for the meaning, says that the project forbids it, and finds by words. A project can only forbid: `external: true` in `flowkit.yaml` is refused, and the project does not open until you correct it.

## When the service does not answer

| Code | Meaning | What to do |
|---|---|---|
| `external_not_allowed` | sending is not allowed by you, or the project forbids it | the command under `enable`. If there is none, the project forbids it |
| `embedding_not_configured` | the address or model is missing, or the named key is not there | set what the message names |
| `embedding_failed` | the service could not be reached or refused | read the reason in the message |
| `semantic_not_installed` | NumPy is missing | install with `--semantic` |

A request waits at most 60 seconds, and a redirect is not followed. None of these stops the search by words. To stop sending: `flowkit config search.external false`, or `flowkit config search.semantic local` to compute on your machine again. What was already sent stays with the service. All settings: [config.yaml](../contracts/config-yaml.md).
