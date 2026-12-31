# What does `flowkit search` return, and where does it look?

`flowkit search <instance> <query>` returns the registered notes of that instance that answer the query best, each with its reference, path, a piece of its exact text, and the notes linked with it. Other instances are searched only if the caller asks with `--in`, `--tree` or `--project`, and then only those [visible](visibility.md) from the acting instance. Search always works by words. It works by meaning as well when a [model](search-models.md) is set up; if it is not, the answer says so under `unavailable` and is still an answer.

How the ranking comes about is described in [the search pipeline](../architecture/search.md). A caller can rely on what stands here, not on a certain order of two similar hits.

## A question and its answer

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Рука"
mkdir robotics/motors
printf '# Датчик тока\n\nINA228 измеряет ток шунта.\n\n## Задержка\n\nПоказания запаздывают на 5 мс.\n' > robotics/sensor.md
printf '# Питание мотора\n\nТок мотора ограничен 3 А.\n' > robotics/motors/power.md
printf '# Захват\n\nСила захвата считается по току мотора.\n' > robotics/arm/grip.md
flowkit register robotics sensor.md motors/power.md
flowkit describe robotics power --about "Ограничения по току"
flowkit describe robotics sensor --about "Как меряется ток"
flowkit register robotics.arm grip.md --about "Как узнать силу захвата"
flowkit link robotics.arm grip based_on robotics:sensor
flowkit link robotics power about sensor
flowkit set robotics works.shunt title="Выбрать шунт" status=active
flowkit set robotics works.shunt status=done outcome="Взят шунт 2 мОм"
-->

<!-- run -->
```sh
flowkit search robotics "ограничен ток мотора"
```

<!-- output -->
```
instance: robotics
searched:
- robotics
results:
- ref: power
  edition: 1
  path: robotics/motors/power.md
  type: note
  fragment: Ток мотора ограничен 3 А.
  heading: Питание мотора
  found_by:
  - lexical
  distance: 0
  via: []
  links:
  - relation: about
    to: sensor
...
truncated: false
methods:
- lexical
unavailable:
- method: semantic
  code: semantic_off
  message: Semantic search is switched off in the settings.
  enable: flowkit config search.semantic local
```

The fields of the answer:

| Field | Meaning |
|---|---|
| `instance` | The acting instance; missing without one |
| `searched` | The addresses that were searched, sorted |
| `results` | The hits, best first |
| `truncated` | `true` if there are more hits than `--limit` let through |
| `methods` | The methods that worked: `lexical` for words, `semantic` for meaning |
| `unavailable` | Methods that did not work, each with `code`, `message` and, where a command helps, `enable`. Missing if all worked |
| `careful` | Only with `--careful`: which model read, how many hits, how many seconds |
| `waiting` | Parts of notes that search by meaning [does not know yet](search-index.md), with their number and the command that finishes them |
| `unreadable` | Instances that could not be searched, with the reason |
| `search_hint` | Once on a machine, when the [default model has changed](search-models.md) |

The fields of a result:

| Field | Meaning |
|---|---|
| `ref` | The [reference](addresses.md) as the acting instance writes it: `power` for its own note, `robotics.arm:grip` for another. It can be passed on to `read`, `link` or a brief as it is |
| `edition` | The registered edition the text belongs to; `null` for a closed work |
| `path` | The path from the project root |
| `type` | The type of the note, `work` for a closed work |
| `fragment` | At most 280 characters of the exact text around most of the words asked for, with `…` where it was cut. If the text has none of the words, the `about` or the title |
| `heading` | The headings above the place, joined with ` > `, such as `Копии > Хранение`. Short sections are searched as one piece, so the place can lie further down in the fragment |
| `found_by` | `lexical`, `semantic`, or `link` for a note that is here only because of its links |
| `formulations` | Which formulations found it (below) |
| `distance`, `via` | 0 and empty for a hit; with `--depth` the number of links from the nearest hit and the way there |
| `links`, `more_links` | The notes linked with it (below) |

A fragment is for deciding what to read. It is no replacement for the note: `flowkit read` gives the path and the state of the file. Scores are not returned, because they mean nothing outside one answer.

No hit is no error: `results` is empty and the exit code is 0.

<!-- run -->
```sh
flowkit search robotics "пингвины" | head -6
```

<!-- output -->
```
instance: robotics
searched:
- robotics
results: []
truncated: false
methods:
```

By words this means that no searched text has any of the words. Capitals, `ё` or `е`, and the grammatical form of a Russian or English word make no difference. Small words such as `и` or `the` count only if the question has no others. By meaning a question nearly always finds something, so an answer with hits does not prove that the wiki knows the topic.

## Where it looks

| Call | Searched |
|---|---|
| `search <instance> <query>` | That instance, without instances nested in it |
| `… --in <address>` | One other instance |
| `… --tree <address>` | An instance and all that lie in its folder, at any depth |
| `… --project` | All instances visible from the acting one |
| `search <query>` | The whole project, seen by nobody in particular: nothing is hidden, and every reference has an address |

On the command line a single word is taken as the query. A question of several words needs quotes, otherwise its first word is taken for an instance.

`--in` with an instance that is not visible is refused with `not_visible`. `--tree` and `--project` leave such instances out without a word; compare `searched` if it matters. Only one of the three can be given:

<!-- run: fails -->
```sh
flowkit search robotics "ток" --in robotics.arm --project
```

<!-- output -->
```
error:
  code: invalid_request
  message: Choose one of in, tree and project.
  details: {}
```

`--type` and `--folder` limit the hits, and each can be given several times. A folder is relative to the searched instances and includes its subfolders. A type may be written with its extension. An unknown type or folder is not refused; it finds nothing.

What is searched is the registered text. An edit that nobody has registered is not found yet, a deleted note is not found any more, and a file that is no note never is. Notes over 4 MiB and files that are not UTF-8 text [are left out](search-index.md).

## Several formulations of one question

The same thing is often called by another name in the notes. `--also` adds up to five other formulations, and all count the same as the query. `formulations` tells which ones found a note, 1 being the query and the others numbered as given:

<!-- run -->
```sh
flowkit search robotics "сила захвата" --also "ток мотора" --tree robotics | grep -A2 'ref:\|formulations'
```

<!-- output -->
```
- ref: robotics.arm:grip
  edition: 1
  path: robotics/arm/grip.md
--
  formulations:
  - 1
  - 2
--
- ref: power
  edition: 1
  path: robotics/motors/power.md
--
  formulations:
  - 2
  distance: 0
--
- ref: sensor
  edition: 1
  path: robotics/sensor.md
--
  formulations:
  - 2
  distance: 0
```

The field is there only if several different formulations were given; the same text twice counts once. The fragment belongs to the formulation that found the note best. The query is a plain text: quotes, `AND` or `*` have no special meaning.

## Links with the best hits

The first five hits show with whom they are linked, so that one search often makes a second one needless. Each entry has `relation`, then `to` if this note links there or `from` if the other note links here, and the `about` of the other note, cut at 120 characters.

- At most six are shown for a hit, `more_links` counts the others. First come notes that also answer the question.
- A linked note that is itself among the results stands last and without `about`.
- Hits after the fifth have only `more_links`.
- Notes in instances that are not visible are neither shown nor counted.

`--depth <0..8>` (0 by default) goes further: it adds the notes that lie up to that many links away as results of their own. They stand after all hits, with `found_by: [link]`, their `distance` and the way in `via`. They are not limited by `--type`, `--folder` or the searched instances, only by visibility: a link may lead out of the instance on purpose.

## `--careful`

With `--careful` a second model reads the first 20 hits together with the query and corrects their order. The other formulations help to find these hits but are not read with them. It takes longer; `careful` in the answer says how long. The model is [downloaded separately](search-models.md). Without it the order stays as it was, and `unavailable` has an entry with `method: careful`.

## Old editions and closed works

Search knows only the registered text of the current edition of a note. The text of [an old edition](editions.md) is never searched, also not with `--archive`.

`--archive` also searches the works that are done or cancelled. They have the reference `works.<name>` and the type `work`:

<!-- run -->
```sh
flowkit search robotics "шунт" --archive | sed -n '/^results/,/type/p'
```

<!-- output -->
```
results:
- ref: works.shunt
  edition: null
  path: robotics/archive/works.yaml
  type: work
```

This is no reference to a note. `flowkit state robotics works.shunt` shows the whole record. Works that are still alive are not searched; [they stand in the entry](entries.md) of their instance. An archive that cannot be read does not stop the search.

## Limits

| What | Limit |
|---|---|
| Results | 20, with `--limit` 1 to 100 |
| Hits considered for each method and formulation | 50, or one more than `--limit` if that is higher |
| Other formulations | 5 |
| Fragment | 280 characters |

There is no `--offset`. When `truncated` is `true`, a more exact question helps more than a longer list.

## Refusals and partial answers

| Code | When |
|---|---|
| `unknown_instance`, `broken_instance` | The acting instance or the one in `--in` or `--tree` does not exist or is disabled |
| `not_visible` | `--in` names an instance that the acting one does not see |
| `invalid_request` | More than one of `--in`, `--tree`, `--project` |
| `invalid_path` | A `--folder` that leaves the instance |
| `schema_validation` | A number out of range, more than five `--also`, an empty query |
| `project_not_approved` | The project is not approved on this machine |

Everything else makes the answer smaller and not a refusal: a missing model, a remote service that does not answer, an instance with a damaged map. **An answer without `unavailable`, `waiting` and `unreadable` is complete**; with one of them "nothing found" means less. A search changes nothing in the project except its index, and may be repeated at any time.

## How to detect a violation

Take a word that stands in one registered note, search for it in the instance of the note, and the note must be among the results unless `truncated` is `true`. Every `fragment` without its `…` must stand in the registered text, the `about` or the title. No result and no link may lead to an instance hidden from the acting one. An answer that lacks a method must name it under `unavailable`.
