# Как добавить в поиск свой эмбеддер, модель или другой способ?

Напишите функцию, которая принимает `SearchContext` и возвращает объект с методами своего протокола, и положите её в `kernel.search_parts` под именем. Сначала попробуйте из своего скрипта через `dispatch(..., setup=…)`: в самом FlowKit ничего не меняется, а используется настоящий индекс пробного проекта. Когда заработает, назовите функцию в `flowkit/kernel/search/defaults.py`, чтобы она была у всех команд.

Берите самую маленькую часть, которая решает задачу:

| Что нужно | Что писать | Где регистрируется в `kernel.search_parts` | Заметка |
|---|---|---|---|
| другая скачиваемая модель смыслового поиска | описание файлов, без кода | `models` | [эмбеддер и модель](add-embedder.md) |
| векторы от другой программы или сервиса | эмбеддер | `embedders` | [эмбеддер и модель](add-embedder.md) |
| ещё один способ находить заметки рядом со словами и смыслом | способ поиска (retriever) | `retrievers` | эта |
| другая модель, перечитывающая лучшие находки | переранжировщик (reranker) | `reranker` | [переранжировщик](add-reranker.md) |
| то, что вообще не работает с индексом | весь сервис поиска | `kernel.services.search` | [весь поиск](replace-search-service.md) |

```mermaid
flowchart LR
    cmd["search"] --> svc["Сервис поиска<br>kernel.services.search"]
    svc --> ret["retrievers:<br>lexical, semantic, ваш"]
    ret --> emb["embedders<br>и models"]
    ret --> fuse["Объединение списков"]
    fuse --> rer["reranker,<br>только с --careful"]
```

Как части работают вместе: [как вопрос превращается в список заметок](../architecture/search.md). Чтобы взять модель или сервис, которые FlowKit уже знает, код не нужен: [смысловой поиск на своей машине](search-by-meaning.md) и [через внешний сервис](search-with-external-service.md).

## Пробный проект

Примеры идут в пробном проекте с экземпляром `robotics` и тремя заметками. Смысловой поиск в нём сначала выключен. `python` — интерпретатор окружения, где установлен FlowKit, например `uv run --project ~/flowkit python`.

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

## Способ поиска: находить слова с опечаткой

Поиск по словам находит «захвата» по «захват», но не «захвта». Это может способ поиска, сравнивающий написание. Сохраните как `nearby.py`:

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

Файл `ask.py` задаёт вопрос с той частью, которую вы назвали, или с `-` без неё:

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

**Думайте прежде всего о `coverage`.** Списки всех способов объединяются по местам в них, а вес находки зависит от того, какую долю вопроса она покрывает. `Nearby` сравнивает отдельные слова, поэтому сообщает, сколько из них нашлось. Способ, ставящий 1 за одно частое слово, вытолкнул бы свои находки выше лучших. Тот, что судит о вопросе целиком, как смысловой поиск, оставляет 1.

**Что в какой метод.** `Nearby` при каждом вопросе читает общие таблицы каталога и ничего не хранит, поэтому большинство его методов пустые. Способ с собственными таблицами наполняет их в `update` и чистит в `remove`. Оба выполняются внутри транзакции индекса и должны быть быстрыми. Медленная работа идёт в `catch_up`: он получает число секунд и вскоре после них останавливается, а `waiting` говорит, сколько осталось.

Имена способов поиска входят в устройство индекса. С новым именем индекс строится заново при следующем поиске, так что ваш `update` увидит каждый документ по разу.

## Сделать постоянным

`setup=` действует только на ваш скрипт. Чтобы часть видели команда `flowkit`, сервер MCP и хуки:

1. Перенесите класс в модуль в `flowkit/kernel/search/`.
2. Назовите его фабрику в `default_parts()` в `defaults.py`, а сервис — в `default_services()` в `flowkit/kernel/api.py`.
3. Напишите тесты в `tests/kernel/search/`. Тамошние фикстуры дают поддельные эмбеддер и переранжировщик, так что ни модели, ни сети не нужно.
4. Оцените качество по вопросам из `tests/kernel/search/search_quality.yaml` до и после. Этот тест требует настоящих моделей в папке из `FLOWKIT_TEST_MODELS` и без неё пропускается.

**Готово, когда** `flowkit index status` показывает ваш способ доступным, вопрос, который раньше не находил, находит свою заметку, а остальные находят то же, что и раньше.

## Когда часть не может работать

Программы нет, сервис не отвечает, модель не скачана. Скажите об этом через `KernelError` из фабрики или из метода и положите в `enable` команду, которая поможет:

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

Поиск не пропадает: остальные способы отвечают, а ответ говорит, какого нет и почему. Берите подходящий код из перечисленных или добавьте новый в `flowkit/kernel/errors.py`. Так ловится только `KernelError`. Любое другое исключение считается ошибкой в программе и срывает весь поиск, поэтому ошибки библиотек превращайте в `KernelError` там, где их вызываете.
