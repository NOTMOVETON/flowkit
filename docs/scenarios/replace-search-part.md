# How do I add an embedder, a model or another search method?

Write a function that takes a `SearchContext` and returns an object with the methods of its protocol, and put it into `kernel.search_parts` under a name. Try it first from a script of your own through `dispatch(..., setup=…)`: nothing of FlowKit changes, and the real index of the trial project is used. When it works, name it in `flowkit/kernel/search/defaults.py`, so that every command has it.

Choose the smallest part that does what you want:

| You want | You write | Registered in `kernel.search_parts` |
|---|---|---|
| Another downloadable model for search by meaning | a description of its files, no code | `models` |
| Vectors from another program or service | an embedder | `embedders` |
| Another way to find notes beside words and meaning | a retriever | `retrievers` |
| Another model that reads the best hits again | a reranker | `reranker` |
| Something that does not work with an index at all | a whole search service | `kernel.services.search` |

How the parts work together is in [How does a question become a list of notes?](../architecture/search.md) To use a model or a service that FlowKit already knows, you need no code: [How do I switch on search by meaning on my machine?](search-by-meaning.md) and [How do I search by meaning with an external service?](search-with-external-service.md)

The examples run in a trial project with the instance `robotics` and three notes. Search by meaning is switched off there at first. `python` is the interpreter of the environment FlowKit is installed in, for example `uv run --project ~/flowkit python`.

<!-- setup
flowkit init
mkdir -p robotics/claims
echo "# Захват проскальзывает на гладких деталях" > robotics/claims/grip.md
echo "# Камера теряет деталь при ярком свете" > robotics/claims/camera.md
echo "# Калибровка датчика момента раз в смену" > robotics/claims/torque.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics .
flowkit config search.semantic off
bin="$(dirname "$(command -v flowkit)")"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$bin/flowkit")' exec '$(sed -n '1s/^#!//p' "$bin/flowkit")' \"\$@\""; } > "$bin/python"
chmod +x "$bin/python"
-->
## A search method: finding words with a typo

Search by words finds "захвата" for "захват", but not "захвта". A retriever that compares spellings can. Save this as `nearby.py`:

<!-- file: nearby.py -->
```python
from difflib import SequenceMatcher
from flowkit.kernel.search.api import Hit, Waiting

class Nearby:
    """Finds notes whose title has a word that is spelled nearly like one of the question."""

    name = "nearby"

    def __init__(self, catalogue):
        self._catalogue = catalogue

    def update(self, document): pass
    def remove(self, document_id): pass
    def catch_up(self, documents, seconds): pass
    def waiting(self, documents): return Waiting()
    def status(self): return {}

    def query(self, text, documents, limit):
        words, hits = text.lower().split(), []
        rows = self._catalogue.db.execute(
            "SELECT documents.id, title, min(chunks.id) AS chunk FROM documents "
            "JOIN chunks ON document = documents.id GROUP BY documents.id").fetchall()
        for row in rows:
            if row["id"] in documents:
                title = row["title"].lower().split()
                near = [max(SequenceMatcher(None, word, other).ratio() for other in title) for word in words]
                known = [ratio for ratio in near if ratio >= 0.8]
                if known:
                    hits.append(Hit(row["id"], row["chunk"], sum(known), len(known) / len(words)))
        return sorted(hits, key=lambda hit: -hit.score)[:limit]

def setup(kernel):
    kernel.search_parts.retrievers["nearby"] = lambda catalogue, context: Nearby(catalogue)
```

<!-- file: ask.py -->
```python
import importlib, sys
from flowkit.kernel.api import dispatch

part, question, *options = sys.argv[1:]
answer = dispatch("search", {"instance": "robotics", "query": question, "careful": "careful" in options}, session="s-1",
                  setup=importlib.import_module(part).setup if part != "-" else None)
for item in answer["results"]:
    print(f"{item['path']}  {', '.join(item['found_by'])}")
print("methods:", ", ".join(answer["methods"]))
for item in answer.get("unavailable", []):
    print("unavailable:", item["method"], item["code"])
```

The second file asks a question with the part you name, or with `-` without one:

<!-- run -->
```sh
python ask.py - "захвта"
echo "--- with nearby"
python ask.py nearby "захвта"
```

<!-- output -->
```
methods: lexical
unavailable: semantic semantic_off
--- with nearby
robotics/claims/grip.md  nearby
methods: lexical, nearby
unavailable: semantic semantic_off
```

**`coverage` is the number to think about.** The lists of all methods are joined by rank, and a hit counts by the share of the question that it covers. `Nearby` compares single words, so it reports how many of them it found. A method that reported 1 for a single common word would push its hits above better ones. A method that judges the question as a whole, as search by meaning does, leaves it at 1.

**What belongs into which method.** `Nearby` reads the shared tables of the catalogue at every question and keeps nothing, so most of its methods are empty. A retriever with tables of its own fills them in `update` and empties them in `remove`. Both run inside the transaction of the index and have to be quick. Slow work goes to `catch_up`, which gets a number of seconds and stops soon after; `waiting` tells how much is left.

The names of the retrievers are part of the layout of the index. With a new one the index is built again at the next search, so your `update` sees every document once.

## An embedder

An embedder turns texts into vectors. `numpy` has to be installed; the packages for local models are not needed. This one knows three subjects and counts their words, which is enough to see the path without a download. Save it as `subjects.py`:

<!-- file: subjects.py -->
```python
SUBJECTS = ({"захват", "деталях", "выскальзывает", "пальцы"}, {"камера", "свете", "ослепла"}, {"датчика", "момента"})

class Subjects:
    id = "subjects-1"
    dim = len(SUBJECTS)
    max_tokens = 512
    pace = None

    def embed_query(self, text):
        words = text.lower().replace("#", " ").split()
        return [float(sum(word in subject for word in words)) for subject in SUBJECTS]

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

def setup(kernel):
    kernel.search_parts.embedders["local"] = lambda context: Subjects()
```

<!-- run -->
```sh
flowkit config search.semantic local > /dev/null
python ask.py subjects "пальцы выскальзывает"
```

<!-- output -->
```
robotics/claims/grip.md  semantic
methods: lexical, semantic
```

No word of the question stands in the note. The vectors were computed during the search and lie in the index now.

| Member | Meaning |
|---|---|
| `id` | Everything that influences the vectors: program, model, revision, prefixes. Vectors are stored under it. If you change the calculation and not the `id`, old and new vectors are compared with each other and nobody notices |
| `dim` | Length of a vector, or `None` until it is known |
| `max_tokens` | Longer texts are cut before they reach you |
| `pace` | A guess in seconds for one chunk, used until this machine was timed, or `None` |
| `embed_documents(texts)`, `embed_query(text)` | One vector for each text; a vector for the question. Many models want another prefix for each |

The name in `embedders` is the value of the setting `search.semantic`. The example replaces `local`, so nothing else had to change. A new name also has to be allowed in `_SEMANTIC` in `flowkit/kernel/config.py`, otherwise `flowkit config` refuses it.

**If your embedder sends texts away,** it has to check `context.config.external` first and raise `KernelError("external_not_allowed", …)` unless it is true. The kernel cannot see what your code does with a text, so this check is yours: [When may the text of a note leave the machine?](../contracts/note-texts-leaving.md) `HttpEmbedder` in `embedders.py` shows it, with the key taken from a secret.

A model that is slow to load belongs into `context.kept.get(key, load)`, so that the MCP server loads it once: [What does a process keep between two commands?](../architecture/long-lived-processes.md)

## A local model without code

An ONNX model that turns a text into a vector needs only an entry in `PRESETS` in `flowkit/kernel/search/models.py`. Its key there is the value of `search.model`. The entry of the smallest model that FlowKit comes with looks like this:

```python
E5_SMALL = LocalModel(
    name="intfloat/multilingual-e5-small", revision=_E5_REVISION,
    url=_hub("Xenova/multilingual-e5-small", _E5_REVISION), licence="MIT", megabytes=136,
    files={"tokenizer.json": "0b44…4c39", …},  # shortened here
    weights="onnx/model_quantized.onnx", max_tokens=512, dim=384, pooling="mean", pace=0.024,
    query_prefix="query: ", document_prefix="passage: ")
```

- `revision` is the full name of a commit, not a branch, and `url` contains it. What was checked today is then what others download later.
- `files` lists every file with its SHA-256, `tokenizer.json` among them. A file with another content is refused.
- `pooling` says how a vector is made of the output: `mean` of all tokens, the `first` token, or `ready` if the graph has an output `sentence_embedding`. It stands in the description of the model. A wrong value gives no error, only bad results.
- `pace` is measured: seconds for one chunk.
- Anybody must be able to download the files without an account, and the licence has to allow it.

Two limits: the text goes through the model one at a time, and only the tokenizer format of `tokenizer.json` is read.

## A reranker

A reranker gets the question and up to 20 texts and returns one number for each, the larger the better. It is asked only with `--careful`. This one prefers short texts, to show the form; save it as `short.py`:

<!-- file: short.py -->
```python
class Short:
    id = "short-1"

    def scores(self, query, texts):
        return [-len(text) for text in texts]

def setup(kernel):
    kernel.search_parts.reranker = lambda context: Short()
```

<!-- run -->
```sh
flowkit config search.semantic off > /dev/null
python ask.py short "захват деталь момента"
echo "--- careful"
python ask.py short "захват деталь момента" careful
```

<!-- output -->
```
robotics/claims/grip.md  lexical
robotics/claims/torque.md  lexical
robotics/claims/camera.md  lexical
methods: lexical
unavailable: semantic semantic_off
--- careful
robotics/claims/grip.md  lexical
robotics/claims/camera.md  lexical
robotics/claims/torque.md  lexical
methods: lexical
unavailable: semantic semantic_off
```

The camera has the shortest title and moves up. The gripper stays first although the reranker likes it least, because the order before counts as much as the new one.

Texts are cut to the `max_tokens` of `kernel.search_parts.reranker_model`; set this too if your model reads more or less. `flowkit fetch-model --reranker` downloads the files that it names.

## The whole search

If neither index nor chunks fit your idea, replace the service. It has four methods, `search`, `follow`, `status` and `update`, described in `SearchService` in `flowkit/kernel/search/api.py`. Save this as `plain.py`:

<!-- file: plain.py -->
```python
class Plain:
    """Looks for the exact text in every note, without an index."""

    def __init__(self, root, context):
        self._context = context

    def search(self, storage, request):
        found = []
        for source in self._context().parts.sources.values():
            if source.archive and not request.archive:
                continue
            for address, versions in source.listing(storage).items():
                documents = filter(None, (source.load(storage, address, name) for name in versions))
                found += [{"path": item.path, "found_by": ["plain"]} for item in documents
                          if item.text and request.text in item.text]
        return {"results": found[:request.limit], "methods": ["plain"]}

    def follow(self, changes): pass
    def status(self, storage): return {"outdated": 0}
    def update(self, storage, *, rebuild=False, seconds=None): return {"updated": 0}

def setup(kernel):
    kernel.services.search = Plain
```

<!-- run -->
```sh
python ask.py plain "при ярком"
```

<!-- output -->
```
robotics/claims/camera.md  plain
methods: plain
```

It still reads the registered documents of all sources, so closed works are found with `--archive` and an edit that nobody registered stays out. A real service also has to respect scope, types, folders and visibility from the `Request`. `scope_of` in `scope.py` does that for the default one, and a service outside the area has to do it itself: a note of an instance that is not visible must not appear in an answer.

## Make it permanent

`setup=` reaches only your script. For the command `flowkit`, the MCP server and the hooks:

1. Move the class into a module in `flowkit/kernel/search/`.
2. Name its factory in `default_parts()` in `defaults.py`, or the service in `default_services()` in `flowkit/kernel/api.py`.
3. Write tests in `tests/kernel/search/`. The fixtures there have a fake embedder and a fake reranker, so no test needs a model or the network.
4. Judge the quality by the questions in `tests/kernel/search/search_quality.yaml` before and after. That test needs real models, in the folder named by `FLOWKIT_TEST_MODELS`, and is skipped without it.

**You are done when** `flowkit index status` lists your method as available and a question that failed before finds its note, while the other questions find what they found before.

## When your part cannot work

Your program is not installed, the service does not answer, the model is missing. Say so with a `KernelError` from the factory or from a method, and put the command that helps into `enable`:

<!-- file: broken.py -->
```python
from flowkit.kernel.api import KernelError

def build(catalogue, context):
    raise KernelError("semantic_not_installed", "The program nearby is not installed.", enable="pip install nearby")

def setup(kernel):
    kernel.search_parts.retrievers["nearby"] = build
```

<!-- run -->
```sh
python ask.py broken "захват"
```

<!-- output -->
```
robotics/claims/grip.md  lexical
methods: lexical
unavailable: semantic semantic_off
unavailable: nearby semantic_not_installed
```

The search is not lost. The other methods answer, and the answer says which one is missing and why. The code should be a listed one that fits, or a new one in `flowkit/kernel/errors.py`. Only a `KernelError` is caught this way. Any other exception is taken for a mistake in the program and ends the whole search, so turn the errors of libraries into a `KernelError` where you call them.
