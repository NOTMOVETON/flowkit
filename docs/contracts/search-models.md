# Which search models are there, and what does each need?

There are three models for search by meaning, chosen as a preset with `search.model`, and one more that reads the best hits again for `--careful`. The default is `embeddinggemma-2`: a download of 232 MB, about 0.4 GB of memory, good for notes in Russian and English. All of them run on the processor of this machine, need no account and no graphics card, and are downloaded only when a person runs `flowkit fetch-model`. Without a model search works by words.

Why this one is the default, with the measurements behind it, is told in [the decision about the search model](../decisions/search-model.md). How to set it up step by step: [search by meaning](../scenarios/search-by-meaning.md).

## The presets

| Preset | Choose it for | Download | Memory | Time for one part of a note | Vector |
|---|---|---|---|---|---|
| `embeddinggemma-2` (default) | Notes in Russian and English | 232 MB | about 0.4 GB | 0.22 s | 768 numbers |
| `embeddinggemma-2-full` | Notes in other languages too | 346 MB | about 0.55 GB | 0.32 s | 768 numbers |
| `multilingual-e5-small` | A slow computer: about ten times as fast, but it finds clearly less | 136 MB | about 0.5 GB | 0.024 s | 384 numbers |

The times were measured on one laptop with four threads and serve FlowKit for the first estimate in `waiting`; yours will differ. A long note has many parts, so the first run over a large project [takes a while](search-index.md). A question itself needs one such step.

The default model understands other languages as well. But its vocabulary was cut down to Russian, English and Dutch, so rare words of other languages fall into small pieces and are found less well. `embeddinggemma-2-full` has the whole vocabulary and takes about 1.4 times as long.

All three read at most 512 tokens at once. Parts of notes are cut so that they fit; nothing of a long note is lost.

## The files

What is downloaded is fixed to a revision, and FlowKit knows the SHA-256 of every file, so the content cannot change behind the name.

| Preset | From, at huggingface.co | Revision | Licence |
|---|---|---|---|
| `embeddinggemma-2` | `ichorid/embeddinggemma-2-mini-ru-en-nl-ONNX` | `adbdab40d804d5fb4c5287c4915eb84def1e70e5` | Apache-2.0 |
| `embeddinggemma-2-full` | `onnx-community/embeddinggemma-2-ONNX` | `daa72c51243991dfcaf9f9137d2c573d8f7790c0` | Apache-2.0 |
| `multilingual-e5-small` | `Xenova/multilingual-e5-small` | `761b726dd34fb83930e26aab4e9ac3899aa1fa78` | MIT |
| for `--careful` | `sshalimov04/ru-reranker-edge-150m` | `aa7d003322b1372533e754d6e24ee85daafffa4f` | Apache-2.0 |

The names of the files and their digests stand in `flowkit/kernel/search/models.py`.

None of the files comes from the authors of the models. The first two are EmbeddingGemma-2 by Google, the third is multilingual-e5-small by Microsoft, each converted by others for the processor with weights of 8 bits. The default was also cut by a third party to its text part and the tokens of three languages. Compared with the export of `onnx-community`, all of its token rows and the last 158 MB of its weights are identical; about 9 MB between them could not be matched one by one. Whoever does not want to rely on this takes `embeddinggemma-2-full`.

## The packages

Local models need the optional packages `numpy`, `onnxruntime` and `tokenizers`, together the extra `semantic` of FlowKit. PyTorch is not needed. If they are missing, `unavailable` has the code `semantic_not_installed`, and `enable` is the exact command for the Python that FlowKit runs in, followed by `&& flowkit fetch-model` (for `--careful` with `--reranker`) when the model is not there either. A [remote service](note-texts-leaving.md) needs only `numpy`.

## The download

`flowkit fetch-model` downloads the chosen preset, `flowkit fetch-model --reranker` the model for `--careful`. Only a person can run it, because the files are run on this computer afterwards. It works outside a project too, and shows before it asks:

```
Download the search model. Search by meaning runs its files on this computer:
  model: intfloat/multilingual-e5-small
  licence: MIT
  size: 136 MB
  from: https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78/
  folder: /home/you/.cache/flowkit/models/intfloat--multilingual-e5-small@761b726dd34f

Type yes to go on:
```

- The files are collected in a temporary folder, compared with their digests, and moved to their place when all are complete. After an error or Ctrl+C nothing is left, and the command can be repeated.
- If the model is already there, nothing is asked or downloaded and the answer has `fetched: false`.
- The digests are compared at the download. Later only the presence of the files is checked.
- The folder belongs to the user, so all projects share it. Deleting it is safe; the model has to be downloaded again. A model that is not used any more is not removed by itself.

**No other command downloads a model.** A search without the files says `model_not_fetched` and names this command. A service or an agent can therefore never start a download.

## Choosing another model

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
-->

<!-- run -->
```sh
flowkit config search.model multilingual-e5-small
```

<!-- output -->
```
Change your settings:
  setting: search.model
  now: not set
  new: multilingual-e5-small

Type yes to go on: yes
key: search.model
value: multilingual-e5-small
```

Then `flowkit fetch-model` brings the files and `flowkit index sync` computes the vectors, all of them; the answer of `config` says under `waiting` how many there are and about how long it takes, once the files are there. The old ones are of no use, because [vectors of two models cannot be compared](search-index.md). Until then search finds the rest by words. The setting holds for all projects of the user. A project may choose its own model in [`flowkit.yaml`](flowkit-yaml.md); the files must be on every machine that works with it.

A preset can also be named by its model, for example `intfloat/multilingual-e5-small`. Any other name is refused, and the setting stays as it was:

<!-- run: fails -->
```sh
flowkit config search.model gemma
```

<!-- output -->
```
error:
  code: unknown_model
  message: 'FlowKit knows no local search model ''gemma''. Choose one of: embeddinggemma-2, embeddinggemma-2-full, multilingual-e5-small.'
...
```

A name that is written into `config.yaml` or `flowkit.yaml` by hand is not checked there; search then goes on by words and says `unknown_model`. Another model than these needs code: [adding a model](../scenarios/replace-search-part.md).

## When the default changes

A new version of FlowKit may come with another default model. A machine that has downloaded only the former one, and has no `search.model` set, does not download anything and does not use the old model silently: it searches by words. The first `status` or `search` of a session says so once on this machine in `search_hint`, with both ways out: the commands to switch (`flowkit fetch-model`, then `flowkit index sync`) and the one to stay (`flowkit config search.model multilingual-e5-small`). Whoever has set `search.model` is not affected by a change of the default.

## The model for `--careful`

It is built for Russian and English, has 156 MB to download, and reads the first 20 hits together with the question. `flowkit search --careful` uses it in addition to the other methods; it also works when search by meaning is switched off. It computes no vectors, so nothing has to be prepared after the download. Its need for memory has not been measured.

## Load on the machine

- A model uses four threads of the processor. `flowkit config search.threads <1..256>` changes this for the user; a project cannot set it. Texts are computed one after another.
- A command in a shell loads the model each time, which takes about half a second, and a search by meaning about one second in all.
- The [MCP server](mcp-server.md) keeps a used model and answers in about 0.1 s. After ten minutes without use it gives the memory back. Each open agent session has a server of its own, so two active sessions hold two copies.
- Nothing runs between commands. FlowKit starts no background process for search.

## Codes

| Code | Meaning | What helps |
|---|---|---|
| `semantic_off` | `search.semantic` is `off` in your settings, or in `flowkit.yaml` | `flowkit config search.semantic local`. If the project switched it off, the message says so, there is no `enable`, and only a change of `flowkit.yaml` helps |
| `semantic_not_installed` | The packages are missing | The command under `enable` |
| `model_not_fetched` | The files are not on this machine | A person runs `flowkit fetch-model`, for `--careful` with `--reranker` |
| `unknown_model` | `search.model` names no preset | Choose one that the message names |
| `model_download_failed` | The download was interrupted or a file has another digest | Repeat it; nothing was left behind |
| `embedding_failed` | The model could not be loaded or run | Read the message. If a file is damaged, delete the folder of the model and download it again |

Except for `model_download_failed` these stand in the answer of a search that works by words, not in a refusal. A violation of this contract would be a search or a session start that opens a network connection for a local model, a file in the model folder whose SHA-256 is not the one in `models.py` right after the download, or an answer by words alone that does not say so.
