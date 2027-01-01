# What may stand in config.yaml of a user?

`config.yaml` holds the settings of one person on one machine, for all their projects. At present these are the settings of search, all under the single key `search`: whether and how to search by meaning, how many threads to use, and which external service may get the text of notes. The file is optional, and so is every field in it. Without it FlowKit searches by words, and by meaning with a model on this machine if one is installed.

The file lies in the configuration folder of FlowKit, usually `~/.config/flowkit/config.yaml`; other places are listed in [Which folders and files does FlowKit use](folders-and-files.md). It is not part of a project and never goes into git.

## A complete example

```yaml
search:
  semantic: http                                     # off, local or http
  http:
    url: https://openrouter.ai/api/v1/embeddings
    model: <model of the service>
    key_secret: openrouter-api-key                   # name of the secret with the key
  external: true                                     # allow sending texts to the service
```

How to set up such a service step by step is described in [How do I search by meaning with an external service](../scenarios/search-with-external-service.md).

## The fields

| Field | Value | Default | Meaning |
|---|---|---|---|
| `search.semantic` | `off`, `local`, `http` | `local` | How to search by meaning: not at all, with a model on this machine, with an external service. Search by words always works |
| `search.model` | name of a model | `embeddinggemma-2` | Which local model. Known are `embeddinggemma-2`, `embeddinggemma-2-full` and `multilingual-e5-small`, see [Which search models are there](search-models.md) |
| `search.threads` | whole number from 1 to 256 | 4 | Threads of the processor for local models |
| `search.http.url` | text | none | Address of the external service, with `http` or `https` |
| `search.http.model` | text | none | Name of the model at the service |
| `search.http.key_env` | text | none | Name of an environment variable that holds the key |
| `search.http.key_secret` | text | none | Name of a [secret](secret-stores.md) that holds the key |
| `search.http.key` | text | none | The key itself |
| `search.external` | `true` or `false` | `false` | Whether texts of notes may be sent to the service |

There is no `format` field. A text must not be blank. `off` needs no quotes, because FlowKit reads it as text.

`semantic: http` alone sends nothing. The service is used only when `external` is `true` as well, and `url` and `model` are set. The two are separate on purpose: one says which way you prefer, the other is your permission. What exactly leaves the machine then is described in [When may the text of a note leave the machine](note-texts-leaving.md).

## Which key is used

The key for the service comes from the first of these that gives one:

1. the environment variable named in `key_env`;
2. the secret named in `key_secret`, looked for among your own secrets first and among those of the project after that;
3. `key`.

If `key_secret` names a secret that is in neither store, or one that is not a single line of plain characters, search does not go on to `key`; it reports `embedding_not_configured`. If `key_env` names a variable that is not set, the next places count, and only when they give nothing either is it an error. Without any of the three fields the service is asked without a key, which suits a server of your own.

Your own store comes before that of the project, so that a cloned project cannot put its key in the place of yours.

Prefer `key_secret`. `key` works, but then the key stands readable in this file. FlowKit shows it as `(hidden)` in its answers and in the question before a change; an editor and a backup show it as it is.

## What a project may change

`search` in [`flowkit.yaml`](flowkit-yaml.md) overrides a part of these settings for one project:

| Setting | From the project | From the user |
|---|---|---|
| `semantic`, `model` | wins if it is there | otherwise |
| `external` | can only say `false` | has to say `true` |
| `threads`, everything under `http` | not possible | always |

So `semantic: http` in a cloned project sends nothing unless you allowed external services for yourself. If you did, it does choose the service, namely yours: the address and the key are never taken from the project. A project with `external: false` is never sent, whatever you allow.

## Changing the file

[`flowkit config`](../reference/commands/settings.md#config) shows the settings and changes one of them. The key is written with dots.

<!-- run -->
```sh
flowkit config search.threads 2
flowkit config search.semantic off
flowkit config
```
<!-- output -->
```
Change your settings:
  setting: search.threads
  now: not set
  new: 2

Type yes to go on: yes
key: search.threads
value: 2
Change your settings:
  setting: search.semantic
  now: not set
  new: off

Type yes to go on: yes
key: search.semantic
value: 'off'
...
config:
  search:
    threads: 2
    semantic: 'off'
```

`--unset` instead of a value removes a field, and its default counts again. It also removes a whole group, as in `flowkit config search.http --unset`.

The command is [for a person](human-commands.md): it runs only in a terminal, shows the old and the new value, and changes nothing before the answer. When the change allows texts of notes to be sent, or changes where they go, the question says so and names the address. An agent cannot change these settings, because they decide what leaves the machine.

The value is checked before the question. A wrong one is refused, and the file stays as it was:

<!-- run: fails -->
```sh
flowkit config search.semantic fast
```
<!-- output -->
```
error:
  code: schema_validation
  message: 'config/search/semantic: ''fast'' is not one of [''off'', ''local'', ''http'']'
  details:
    label: config
    pointer: /search/semantic
    constraint: enum
```

You may also edit the file by hand; the next command reads it. `config` keeps your comments when it changes something, as described in [How does FlowKit read and write its YAML files](yaml-files.md). The file that `config` creates can be read and written by you alone.

## What is refused

| Mistake | Code |
|---|---|
| Unknown field, a value of another kind, `threads` outside 1 to 256, blank text | `schema_validation` |
| No valid YAML, or an empty file; `{}` is allowed | `invalid_yaml` |
| The file is a link or a folder; FlowKit does not follow a link here | `invalid_path` |

When the file itself is wrong, the message names the file and the field or the line, and `source` in the details is the path. A value that might be the key of the service is never repeated. `flowkit config` cannot repair such a file, because it reads it first. Correct it in an editor:

<!-- setup
echo "serch: {semantic: local}" > "$FLOWKIT_HOME/config/config.yaml"
-->
<!-- run: fails -->
```sh
flowkit config search.semantic local
```
<!-- output -->
```
error:
  code: schema_validation
...
    pointer: ''
    constraint: additionalProperties
```

The message, left out above because it contains the path, reads:

> ~/.config/flowkit/config.yaml cannot be used. Additional properties are not allowed ('serch' was unexpected). A person has to correct this file in an editor; flowkit config can change it only after that.

Until then `config`, `search` and `index` fail. Opening instances and skills, notes and works go on.

`flowkit config` checks two more things in a new value, and stores nothing when one is wrong:

| Mistake | Code |
|---|---|
| `search.model` is a name FlowKit does not know | `unknown_model` |
| `search.http.url` does not begin with `http://` or `https://`, has no host, or has a name or password in it: the key belongs into `key_secret` | `invalid_value` |

It does not judge what stood in the file before. So a wrong name written by hand does not stop a change of another setting.

Other mistakes show only when search needs the setting. Search by words goes on, and the answer of `search` says under `unavailable` why there is no search by meaning:

| Mistake | Code in the answer |
|---|---|
| `model`, written by hand, is a name FlowKit does not know | `unknown_model` |
| `semantic: http` without `external: true` | `external_not_allowed` |
| `url` or `model` of the service is missing, `url` was written by hand and is no address, or no key is found | `embedding_not_configured` |

When `flowkit config` runs inside an approved project, it shows this at once after a change below `search`, in the same field `unavailable`, also when the `flowkit.yaml` of the project has switched search by meaning off. Whether the address and the key are right shows only when the service is asked: `embedding_failed`.
