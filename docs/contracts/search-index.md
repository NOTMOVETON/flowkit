# When is the search index up to date?

For search by words it is up to date in every answer: before it searches, `flowkit search` compares the index with the maps and reads what has changed since, for example after `git pull`. For search by meaning a vector has to be computed for every part of a note, and that takes time. A search spends about two seconds on it, finds the remaining parts by words, and says under `waiting` how many there are. `flowkit index sync` computes all of them. Nobody has to call `index` for correct results by words.

The index lies in `.flowkit/index/`. It is made from the notes, belongs to this machine and [never goes into git](folders-and-files.md). Deleting it costs only the time to build it again.

## What brings it up to date

| Event | Words | Meaning |
|---|---|---|
| A command that changes the map: `register`, `accept`, `describe`, `move`, `forget` | At once | Parts that are gone are removed; nothing is computed |
| `flowkit search` | Everything that differs from the maps | About two seconds of work, at least one batch, on the instances that are searched |
| `flowkit index sync` | Everything, in all instances | Everything that is missing |
| `flowkit index rebuild` | Everything again | Everything again |
| Changing the model | Nothing | All vectors are out of date |

A registration waits at most one second if another process is using the index, and a failure of the index never makes it fail. The next search repairs what was missed.

What counts is the [registered text](registration.md). An edit is found after it was registered, not before:

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
printf '# Захват\n\nСила считается по току мотора.\n' > robotics/grip.md
flowkit register robotics grip.md
flowkit set robotics works.shunt title="Выбрать шунт" status=active
flowkit set robotics works.shunt status=done outcome="Взят шунт 2 мОм"
-->

<!-- run -->
```sh
printf '# Захват\n\nСила считается по датчику давления.\n' > robotics/grip.md
flowkit search robotics "давление" | grep 'results\|ref'
flowkit register robotics grip.md > /dev/null
flowkit search robotics "давление" | grep 'results\|ref'
```

<!-- output -->
```
results: []
results:
- ref: grip
```

If the text of the registered edition is not kept on this machine, for example in a fresh clone with an edited file, the file as it is now stands in for it until the note is registered.

An instance that was disconnected leaves the index. One whose map cannot be read keeps what the index has of it, and the search names it under `unreadable`.

## `flowkit index`

<!-- run -->
```sh
flowkit index status
```

<!-- output -->
```
outdated: 1
documents: 1
skipped: 0
chunks: 1
methods:
  lexical:
    available: true
  semantic:
    available: false
    code: semantic_off
    message: Semantic search is switched off in the settings.
    enable: flowkit config search.semantic local
```

The one outdated document here is the work that was closed: registering a note updates its entry in the index at once, closing a work does not, and the next search or `sync` picks it up.

`status` is the default and changes nothing. The index always covers all instances and the closed works, whatever a search looks at.

| Field | `status` | `sync`, `rebuild` | Meaning |
|---|---|---|---|
| `outdated` | yes | no | Documents that differ from the maps now |
| `updated`, `removed` | no | yes | Documents that were read again, and that left the index |
| `documents` | yes | yes | Notes and closed works in the index |
| `skipped` | yes | yes | Files that are registered and cannot be searched |
| `chunks` | yes | yes | The parts the documents are cut into |
| `methods` | yes | yes | For each method `available`, or `code`, `message` and `enable`. With meaning also `embedder`, `embedded_chunks` and, after a run, `embedded_now` |
| `waiting` | if any | if any | Parts without a vector: `chunks` and a `message` with the time they will take |

A file is skipped if it is larger than 4 MiB, holds a zero byte or is not UTF-8. It stays a registered note, only search does not see it.

## Computing vectors takes time

`sync` can run for minutes in a large project, so it is made to be interrupted:

- Every batch is stored as soon as it is ready. Ctrl+C, a cancelled call or a crash loses at most the batch being computed; the next run goes on from there.
- `--seconds <n>` stops soon after that time. The limit is looked at between batches, and the words are always brought up to date completely, so a run can take somewhat longer.
- In a terminal it shows how many parts are ready and about how many minutes are left. The estimate uses the pace of this machine once 16 parts were timed, before that the pace measured for the model.
- Other commands work meanwhile. A note registered during a run is left for the next one.

`waiting` appears in the answers of `search` and `index`, and also when `fetch-model` or a change of a search setting creates work. Its message names the command `flowkit index sync`.

## What is computed again

A vector is kept for the text of a part together with the exact model that made it. So:

| Change | Computed again |
|---|---|
| A few words in a long note | The parts whose text changed |
| Another path, id or type | Nothing |
| Another `about` or title of the note | All parts of this note, because both stand in the text of every part |
| Another model, another revision of it, or another remote service | Everything |

Going back to a former model computes everything again too; vectors of two models are not kept side by side.

## Repair

A damaged index is noticed when it is opened and built anew. `flowkit index rebuild` does the same by hand; it deletes the vectors as well, so with a model it can take long. Use it when an answer names it under `enable`, not as a routine: `sync` finds everything that a rebuild would find.

| Code | Meaning | What to do |
|---|---|---|
| `store_busy` | Another process has held the index for 15 seconds | Repeat the call |
| `index_error` | The index cannot be read or written | `flowkit index rebuild` |
| `embedding_failed` | The model or the service failed, or gives vectors of another length than before | Read the message; in the last case `flowkit index rebuild` |
| `unsafe_store` | A symbolic link stands where a file of the index should be | Remove it; FlowKit does not follow it |
| `schema_validation` | `--seconds` is below 1 | Correct it |

<!-- run: fails -->
```sh
flowkit index sync --seconds 0
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'index/seconds: 0 is less than the minimum of 1'
  details:
    label: index
    pointer: /seconds
    constraint: minimum
```

A trouble with vectors never stops search by words. It stands in the answer under `methods` or `unavailable`.

## What is not guaranteed

Search by meaning is incomplete as long as `waiting` is there, and the answer does not say which notes are missing by meaning. Text that is in no registered note is never found, even if it stands in the instance. Two machines may give slightly different orders, because one of them has all vectors and the other has not.

To check the index itself, compare `flowkit index status` after a `sync`: `outdated` must be 0, and with a working model `embedded_chunks` must equal `chunks` and `waiting` be absent. If a `rebuild` changes the results of a search by words, `sync` has missed something, and that is a defect.
