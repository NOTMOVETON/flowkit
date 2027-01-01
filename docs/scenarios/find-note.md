# How do I find a note when I do not remember its words?

Ask the question in several ways at once: the question as it came to you in `query`, and two or three other formulations in `--also`, one of them in the terms an expert would use, in Russian and in English where the terms differ. Notes that several formulations find rise. If the answer is still not there, look at the links of the good hits, widen where you search, then ask for `--careful`.

The participant is the agent; you ask it something like "мы разбирались, почему дёргается рука, что там было?". The starting state: the survey `обзор-dds` in `robotics`; in `robotics.arm` the measurements `замеры-стенда`, a latency budget that links to the survey with `based_on`, and a closed work about jitter. Search by meaning is not installed here, which is the harder case: search by words only.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
mkdir -p robotics/обзоры robotics/arm/решения
printf '# Обзор DDS\n\nDDS передаёт сообщения без брокера. Задержка зависит от настроек QoS.\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Замеры стенда\n\nПериод цикла плавает от 8 до 14 мс при нагрузке на сеть.\n' > "robotics/arm/решения/Замеры стенда.md"
printf '# Бюджет задержки\n\nНа обмен сообщениями отводим 4 мс.\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics обзоры
flowkit register robotics.arm решения
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds
flowkit set robotics.arm works.джиттер title="Убрать джиттер манипулятора"
flowkit set robotics.arm works.джиттер status=done outcome="Помог отдельный сетевой интерфейс" materials+=замеры-стенда
-->

## One formulation is often not enough

<!-- run -->
```sh
flowkit search robotics.arm "почему рука дёргается"
```

<!-- output -->
```
instance: robotics.arm
searched:
- robotics.arm
results: []
...
```

No note says "дёргается". Search by words matches word forms, Russian and English, so "замеры" finds "замер", but it cannot know that twitching is jitter. Say it in other words:

<!-- run -->
```sh
flowkit search robotics.arm "почему рука дёргается" --also "джиттер управления" "период цикла плавает" "control loop jitter"
```

<!-- output -->
```
...
results:
- ref: замеры-стенда
  edition: 1
  path: robotics/arm/решения/Замеры стенда.md
  type: note
  fragment: Период цикла плавает от 8 до 14 мс при нагрузке на сеть.
  heading: Замеры стенда
  found_by:
  - lexical
  formulations:
  - 3
  distance: 0
  via: []
truncated: false
...
```

`formulations` says which of your wordings found the note, counting from 1 for the query itself: here the third. This helps more than anything else when you do not remember the words of a note, so agents are told to search like this always. At most five formulations go into `--also`. A match in words counts for more the more words of your formulation it covers, and a rare name or identifier, such as `CycloneDDS`, always counts fully.

## Where it looks

With an instance, only its notes are searched. Without one, all notes of the project. Three arguments change that, and only one of them may be given:

| Argument | Searched |
|---|---|
| `--project` | every instance [visible](../contracts/visibility.md) from yours |
| `--tree <address>` | that instance and the instances inside its folder |
| `--in <address>` | that instance instead of yours |

<!-- run -->
```sh
flowkit search robotics.arm "задержки сообщений" --project
```

<!-- output -->
```
instance: robotics.arm
searched:
- robotics
- robotics.arm
results:
- ref: бюджет-задержки
...
  links:
  - relation: based_on
    to: robotics:обзор-dds
- ref: robotics:обзор-dds
...
```

`--type` and `--folder` narrow the search to notes of some types or folders; a folder is relative to the instance. A result has the `ref` to read it with, the file, a `fragment` of the text and its heading. The first five results also show their `links`, at most six each, with `more_links` counting the rest: what the note rests on or is used by, and what each of those is about. The answer is often in one of them, so read those before asking again.

`--depth 1` adds to the results the notes one link away from the found ones, also in other visible instances:

<!-- run -->
```sh
flowkit search robotics.arm "задержки сообщений" --depth 1
```

<!-- output -->
```
...
- ref: robotics:обзор-dds
...
  found_by:
  - link
  distance: 1
  via:
  - бюджет-задержки
...
```

`--archive` adds closed works, with their title, question, outcome and the rest of their text:

<!-- run -->
```sh
flowkit search robotics.arm "джиттер манипулятора" --archive
```

<!-- output -->
```
...
- ref: works.джиттер
  edition: null
  path: robotics/arm/archive/works.yaml
  type: work
...
```

`flowkit state robotics.arm works.джиттер` shows the whole record, and its `materials` lead back to the measurements.

## When nothing fits

Go in this order:

1. Drop `--type` and `--folder`, and widen the scope to `--project`.
2. Read the `links` of a hit that is close but does not answer.
3. Add `--careful`: a second model reads the best 20 results together with the question and reorders them. It takes a few seconds. It needs the optional packages and a model of its own, but not search by meaning itself ([how to install both](search-by-meaning.md)); without them the answer says so under `unavailable` and keeps the order.
4. Look at what there is: `flowkit map <instance>` lists folders and notes with their `about`.

```sh
flowkit search robotics.arm "почему рука дёргается" --also "джиттер управления" --project --careful
```

The answer always says which methods it used, under `methods`, and what it could not use, under `unavailable`, with the command that helps. A failing method never fails the search. `truncated: true` means there were more results than `--limit`, 20 by default and at most 100. Everything a search returns and how it ranks is [in the contract of search](../contracts/search.md).

What was found is the record, not the limit of the answer: to an exact question the agent gives what is recorded or can be looked up, or says that there is nothing, and in a discussion it [adds its own view beside them](../decisions/own-view-beside-notes.md).

Installing search by meaning changes the first example: it finds notes that share no word with the question ([how to switch it on](search-by-meaning.md)). Several formulations still help then.

## If the note was never registered

The same wiki, but the note with the answer was written with a shell command and not registered. Search looks only at registered notes, so no wording finds it.

<!-- run -->
```sh
printf '# Антидребезг\n\nРука дёргается из-за дребезга датчика.\n' > robotics/arm/решения/Антидребезг.md
flowkit search robotics.arm "рука дёргается"
```

<!-- output -->
```
instance: robotics.arm
searched:
- robotics.arm
results: []
...
```

[`flowkit problems`](tidy-notes.md) lists such files under `unregistered`. After registration the same search finds it:

<!-- run -->
```sh
flowkit register robotics.arm решения/Антидребезг.md
flowkit search robotics.arm "рука дёргается"
```

<!-- output -->
```
...
results:
- ref: антидребезг
...
```

The goal is reached when you have the `ref` of the note and have read its file; `flowkit read robotics.arm антидребезг` gives the path and tells whether the file changed since it was registered. An edit that is not registered is not searched either: as long as this machine has the registered text, that is what the index holds.
