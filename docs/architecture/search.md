# How does a question become a list of notes?

A search first brings its index up to date, then asks one or two independent methods for the best notes, and joins their lists into one. Search by words always works. Search by meaning joins in when it is switched on and its model is there. The scores of the two methods cannot be compared, so the lists are joined by rank and by how much of the question each hit covers. On request a slower model reads the best 20 hits again and links of the found notes are followed.

The area `search` reads notes and never changes them. The notes and their maps are the source of truth; everything search stores can be deleted and is built again.

## The way of one question

`flowkit search "почему захват проскальзывает" --also "gripper slips"` goes through these steps. The files are in `flowkit/kernel/search/` unless said otherwise.

1. **The request.** `commands/search.py` makes a `Request`: the question and its other formulations, the instance it is asked from, filters, limit, depth. Search is opened as a service, `kernel.search`.
2. **The scope** (`scope.py`). Which instances are searched: the named one, a list, or all.
3. **The index is refreshed** (`index.py`). Each source of documents lists its documents with a version. The index compares the versions with its own and reads only the texts that differ.
4. **Filters** (`catalogue.py`). Scope, type and folder give a set of documents. Methods rank only within this set, so a filter never wastes places in the list.
5. **Each method answers each formulation** (`lexical.py`, `semantic.py`). It returns at most 50 documents, or one more than `--limit` if that is larger. For each document it names the best chunk and the share of the question that this document covers.
6. **Fusion** (`fusion.py`) makes one list.
7. **Careful reading** (`careful.py`), only with `--careful`.
8. **Links** (`graph.py`), only with `--depth` above 0.
9. **The answer** (`describe.py`): the shown fragment, the links of the best hits, what was searched, what was not available.

What the fields of the answer mean is in [What does flowkit search return, and where does it look?](../contracts/search.md)

## How lists are joined

A hit adds this to the score of its document:

```
coverage³ / (5 + rank)
```

`rank` begins with 1 in each list. `coverage` goes from 0 to 1, with one exception explained below. The sum runs over all methods and all formulations, and all of them count the same.

The rank alone would be the usual way to join lists. It has a weakness here: the note at the top of the list by words may share only one common word with a question of six. The cube of the coverage takes care of that. A hit with half of the words counts for an eighth, one with a third of them for a twenty-seventh. The constant 5 is small, so the first place is worth clearly more than the fifth: 0.167 against 0.1.

The function can be called by itself; `python` is the interpreter of the environment FlowKit is installed in. In this example the list by words has document 1 with all words of the question and document 2 with a third of them; the list by meaning has 3 before 1.

<!-- setup
flowkit init
mkdir -p robotics/claims && echo "# Захват" > robotics/claims/grip.md
flowkit connect core robotics --name robotics --description "Wiki about robots"
flowkit register robotics claims/grip.md --about "Why the gripper slips"
bin="$(dirname "$(command -v flowkit)")"
{ echo '#!/bin/sh'; echo "PYTHONPATH='$(sed -n "3s/.*'\(.*\)'.*/\1/p" "$bin/flowkit")' exec '$(sed -n '1s/^#!//p' "$bin/flowkit")' \"\$@\""; } > "$bin/python"
chmod +x "$bin/python"
-->
<!-- file: join.py -->
```python
from flowkit.kernel.search.api import Hit
from flowkit.kernel.search.fusion import fuse

words = [Hit(1, 11, 7.9, 1.0), Hit(2, 21, 3.1, 1 / 3)]
meaning = [Hit(3, 31, 0.81), Hit(1, 12, 0.78)]

for title, rankings in (("one formulation", [{"lexical": words, "semantic": meaning}]),
                        ("a second one finds 2 completely",
                         [{"lexical": words, "semantic": meaning}, {"lexical": [Hit(2, 22, 8.0, 1.0)]}])):
    print(title)
    for item in fuse(rankings):
        print(f"  document {item.document}  score {item.score:.3f}  chunk {item.chunk}  {', '.join(item.found_by)}")
```

<!-- run -->
```sh
python join.py
```

<!-- output -->
```
one formulation
  document 1  score 0.310  chunk 11  lexical, semantic
  document 3  score 0.167  chunk 31  semantic
  document 2  score 0.005  chunk 21  lexical
a second one finds 2 completely
  document 1  score 0.310  chunk 11  lexical, semantic
  document 2  score 0.172  chunk 22  lexical
  document 3  score 0.167  chunk 31  semantic
```

Document 1 leads because both methods have it. Document 2 stood second by words and still comes last with 0.005, since it has only a third of the question. A second formulation that it answers completely lifts it above document 3. The chunk shown to the reader comes from the hit that added most: 22 and not 21.

## Search by words

Every chunk is stored in an FTS5 table of SQLite with the tokenizer `unicode61`, as normalised text: lower case, `ё` as `е`, and each word cut to its stem by the Snowball rules, the Russian ones for Cyrillic words and the English ones for Latin words (`normalize.py`). The question goes through the same steps, so "проскальзывает" finds "проскальзывание". Words such as "why" or "почему" are dropped, unless the question has nothing else. A chunk with any of the remaining words is a hit. The order comes from BM25, where a word in the title, in the headings or in the description counts twice as much as one in the text.

The coverage of a document is the largest share of the words of the question that one of its chunks has. Words spread over several chunks do not add up.

**A rare name counts more.** Documents that have a rare name of the question get the coverage 1.1, whatever else the question says, because who writes such a word wants the documents that have it. A word is taken for a name if one of these is true:

- it has a digit among letters, such as `mx6602`, or `_`, such as `grip_force`;
- it has a capital letter where a sentence has none, so not only the first letter of a sentence, and the question is not all in capitals;
- it is a number of 4 digits or more;
- it has Latin letters in a question with Cyrillic ones.

The name is rare if at most 3 documents have it, or at most 2 % of all documents in the index if that is more. A name of several parts counts only where one chunk has all of them.

## Search by meaning

An embedder turns each chunk into a vector and the question too; the hits are the documents with the highest cosine. The vectors lie as float32 values in one file, and all of them are compared. There is no approximate index: for the size of a project of notes the full comparison is quick enough, and it cannot miss a document.

Every text has some similarity with every other one, so the list has to end somewhere. With more than 10 documents only those are hits whose similarity is at least half-way between the average and the best. The coverage of these hits is always 1, since the model looks at the question as a whole.

Which models there are is in [Which search models are there, and what does each need?](../contracts/search-models.md) The runner for local models is `inference.py`; the network is used only by the service of your choice and by `fetch-model`.

## Careful reading and links

With `--careful` a reranker reads the first 20 documents, each as its best chunk together with the first formulation. Its order and the order before it are joined by the same kind of formula with the constant 10, so agreement of both is worth more than one first place. Documents below 20 stay where they are. If its model is missing, the order stays and `unavailable` names `careful`.

Links are followed after ranking. `--depth 1` adds the notes that the hits link to and those that link to them, in both directions and through all instances visible from the asking one, even outside the searched scope. They stand after all direct hits, sorted by distance. The filters by type and folder do not apply to them. Without `--depth` the answer shows the links of the best hits beside them, without any influence on the order. The reasons are in [the decision about links beside hits](../decisions/links-beside-hits.md).

## From a note to chunks

`chunk.py` splits a text at its headings. A section longer than 400 tokens is split between paragraphs. The next piece repeats the end of the last paragraph, up to 40 tokens and 200 letters. A section below 60 tokens is joined with its neighbour if both fit into 400. A paragraph that is too long alone is cut at line ends, then at sentences, then at spaces. A block of code stays whole as long as it fits and is never repeated. "Token" here is an estimate from the letters, so the chunker does not depend on a model.

Each chunk carries a context: the title of the note and the headings above it. For its vector the description of the note, `about`, is added to every chunk, because a chunk from the middle often does not say what it is about. For search by words the description stands in the first chunk only. Otherwise a word of it would be found in every chunk of the note.

Files above 4 MiB, binary files and texts that are not UTF-8 are listed as documents and not searched; `index status` counts them as `skipped`.

## How the index stays current

The version of a document is made from what the map says: path, type, description, edition and the digest of the registered text. Step 3 therefore needs no text for a note that did not change, only the maps. This is why changes that came with `git pull` are found without any notice to search.

| Moment | What happens |
|---|---|
| A note is registered | The observer in `commands/search.py` puts its words into the index at once. It waits at most 1 s for a busy index and swallows a failure, since the next search finds what was missed |
| A search begins | Documents are compared and the changed ones are read. Then missing vectors are computed for about 2 s |
| `index sync` | The same, without the limit of 2 s, or with the one given by `--seconds` |
| `index rebuild` | The files are deleted first |

A vector is stored under the digest of the chunk content and the id of the embedder. If a note is edited in one section, the other chunks keep their vectors. If an old text comes back with another git branch, its vectors are still there until the next complete `index sync` removes those that no chunk uses. Vectors are computed in batches that begin with 4 chunks and double up to 64 as long as a batch takes less than half a second; each batch is stored at once, so an interrupted run goes on where it stopped. When the index is up to date from the point of view of a reader is in [When is the search index up to date?](../contracts/search-index.md)

An edit that nobody has registered is not searched. The index takes the registered text from the copy that storage keeps. Only when this copy is missing too, for instance in a fresh clone with an edited file, does it take the text as it is, under a version that makes the next search look again.

## What is replaceable, and what is derived

`api.py` has the protocols, and `defaults.py` names the parts used without further registration.

| Part | Default |
|---|---|
| Sources of documents | notes (`notes.py`) and closed works (`commands/closed_works.py`, asked only with `--archive`) |
| Chunker | `chunk.py` |
| Retrievers | `lexical`, `semantic` |
| Embedders | `local`, `http` |
| Reranker | a local model |

The set of retrievers and the id of the chunker are written into the index as its layout. If either changes, the whole folder is made anew, vectors included. Another embedder keeps the layout, the documents and the words, and computes only the vectors again.

Everything lies in `.flowkit/index/`: the database with documents, chunks and words, and the file of the vectors beside it. There is no other copy and none is needed.

## When a part fails

**A method fails** while it is built, while it catches up or while it answers. It is taken out of this search, `unavailable` names it with a code and, if there is one, the command that helps, and the other method answers alone. A search that finds its model missing is still a search by words.

**The index is damaged or has another layout.** It is deleted and built again within the same search. The reader notices a longer wait. An error in the middle of a query is `index_error` with `flowkit index rebuild`.

**Another process writes the index.** SQLite lets one write at a time; the search waits up to 15 s and then answers `store_busy`.

**A map cannot be read,** for example with conflict marks after a merge. The documents of this instance stay in the index as they were last seen, and the answer lists the instance under `unreadable`. An instance that was disconnected is different: its documents are removed.

**A note changes while a search runs.** The numbers of chunks change with a new registration. A hit whose chunk no longer exists is left out of this answer.

## Where to put a change

A wish such as "titles should count more" belongs to one method: the weights are in `lexical.py`. "Notes that others link to should come first" cannot be put there, because it concerns the joined list; `fusion.py` is the only place that sees all hits. And a rule such as "closed claims last" is not for search at all, since types belong to extensions; a filter in the call does this. How to register another part is in [How do I add an embedder, a model or another search method?](../scenarios/replace-search-part.md)
