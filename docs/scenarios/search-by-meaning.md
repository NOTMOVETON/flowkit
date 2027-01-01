# How do I switch on search by meaning on my machine?

In your terminal: install the packages with `~/flowkit/scripts/install.sh --force --semantic`, download the model with `flowkit fetch-model`, then run `flowkit index sync`. The setting is on already (`search.semantic` is `local`), so nothing has to be configured. From then on `search` also finds notes that say the same in other words. The model is about 232 MB, needs no account, and after the download nothing uses the network.

You are the owner. [The program is installed](install-program.md) and your project has notes. Search [finds them by words](find-note.md), and you want it to find them when the question uses different ones. Search by words needs nothing of what follows and stays in use.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
printf '# Задержка контура\n\nЗадержка контура управления не больше 5 мс.\n' > robotics/latency.md
flowkit register robotics latency.md
-->

## What words alone miss

<!-- run -->
```sh
cd ~/wiki
flowkit search robotics "за какое время система должна ответить"
```

<!-- output -->
```
instance: robotics
searched:
- robotics
results: []
truncated: false
methods:
- lexical
unavailable:
- method: semantic
  code: semantic_off
  message: Semantic search is switched off in the settings.
  enable: flowkit config search.semantic local
```

The note on the delay of the control loop answers this question and shares no word with it. `methods` says what searched, and `unavailable` says what did not and what to do; here search by meaning was switched off with `flowkit config search.semantic off`. On a machine that has never had it, the code is `semantic_not_installed` or `model_not_fetched`, and `enable` or the message names the next command.

## Install, download, index

```sh
~/flowkit/scripts/install.sh --force --semantic
flowkit fetch-model
flowkit index sync
```

Step by step:

1. The script reinstalls the program with three more packages, NumPy, ONNX Runtime and Tokenizers, which the Python package names the extra `semantic`. If you installed the program another way, run instead the command that `flowkit search` prints under `enable`; it adds them to the Python of the installed program.
2. `fetch-model` shows the model, its licence, size, address and folder, and asks, because FlowKit will run its files on your computer. It checks each downloaded file against a fixed checksum and stops with `model_download_failed` when one does not match or cannot be fetched; run it again then. The files go to the [cache folder](../contracts/folders-and-files.md), so all your projects share them.
3. `index sync` computes a vector for each part of each note of the project and shows how far it is.

These three commands were not run for this note, because they need the network.

## Check the result

`flowkit index` lists under `methods` both `lexical` and `semantic` with `available: true`, and nothing under `waiting`. The same question now finds the note, and the hit names `semantic` under `found_by`. Each hit still says which methods found it, and [search by words goes on beside the meaning](../contracts/search.md): neither replaces the other.

## How long indexing takes

On a laptop (Ryzen 7 260, four threads), with the default model, these times were measured:

| Work | Time |
|---|---|
| one part of a note | about a quarter of a second |
| 100 short notes | a minute or two |
| 1,500 notes with 20,000 parts | 80 minutes |
| one edited note | 3 to 6 seconds |
| a search from the command line | about 1 second |
| a search in an open session of an agent | about 0.1 seconds |

They are measurements of one machine, not promises. You do not have to wait:

- **Ctrl+C** stops `index sync`; each batch is stored, and the next run goes on from there.
- A search does a part of the indexing by itself, for about two seconds, and reports how many parts are `waiting`. Those are found by words only.
- Later only notes that changed are computed again.

An agent can run `flowkit index sync` too.

## Choose the model, threads and careful search

The default, `embeddinggemma-2`, is meant for notes in Russian and English and takes about 0.4 GB of memory while it works. For other languages take `embeddinggemma-2-full`, which is about 1.4 times as slow. On an old computer take `multilingual-e5-small`, which is about ten times as fast and finds clearly less. Downloads, licences and memory of each: [the search models](../contracts/search-models.md).

```sh
flowkit config search.model multilingual-e5-small
flowkit fetch-model
flowkit index sync
```

Another model means new vectors for every note, and the answer of `config` says how long that takes. A name that FlowKit does not know is refused, and the setting stays as it was:

<!-- run: fails -->
```sh
flowkit config search.semantic local
flowkit config search.model multilingual-e5
```

<!-- output -->
```
...
error:
  code: unknown_model
  message: 'FlowKit knows no local search model ''multilingual-e5''. Choose one of: embeddinggemma-2, embeddinggemma-2-full, multilingual-e5-small.'
...
```

`flowkit config search.model --unset` returns to the default.

A model uses four threads of the processor. `flowkit config search.threads 2` leaves more for other programs; eight threads make the first indexing about a quarter shorter, while more threads hardly finish an edited note sooner and cost about three times the processor time. In a session of an agent the model stays in memory while it is used and is released after ten idle minutes.

**Careful search.** `flowkit search … --careful` lets a second model read the best 20 hits together with the question and order them again. It takes 2 to 3 seconds more. It is a download of its own, 156 MB:

```sh
flowkit fetch-model --reranker
```

Without it a careful search answers in the usual order and names under `unavailable` everything that is missing: the packages, the model, or both in one command.

## When it does not work

The search goes on by words and names the reason under `unavailable`. Run the command that stands there under `enable`: for missing packages, a missing model or a setting that is off it is the next step, and the next search names what is still missing. Three cases have no such command. After `unknown_model` set a name that the message offers, or `--unset`; if the name stands in `flowkit.yaml`, correct it there. After `embedding_failed` read the message; when a file of the model is damaged, delete the folder of the model and fetch it again. All codes stand with [the search models](../contracts/search-models.md).

The third case is a project that decides for itself. With `search: {semantic: off}` in `flowkit.yaml` it switches search by meaning off, or it chooses another model there; its setting wins over yours. The code is then `semantic_off` too, and the message names `flowkit.yaml`: change it there, if the project may be searched by meaning.

To compute the vectors on a service instead of this machine: [an external service](search-with-external-service.md).
