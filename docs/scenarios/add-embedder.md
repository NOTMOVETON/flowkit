# Как подключить свой эмбеддер или другую локальную модель?

Эмбеддер превращает тексты в векторы. Если это другая программа или сервис, напишите класс и положите его в `kernel.search_parts.embedders`. Если это ONNX-модель, кода не нужно: хватит описания её файлов в `flowkit/kernel/search/models.py`.

Пробный проект тот же, что в [заметке о своих частях поиска](replace-search-part.md): экземпляр `robotics` с тремя заметками, смысловой поиск выключен. Скрипт `ask.py` оттуда задаёт вопрос с названной частью (`python ask.py <модуль> "вопрос"`) и печатает находки, `methods` и `unavailable`. `python` — интерпретатор окружения, где установлен FlowKit.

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
cat > ask.py <<'PY'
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
PY
-->
## Эмбеддер

Нужен установленный `numpy`; пакеты для локальных моделей не нужны. Этот эмбеддер знает три темы и считает их слова: этого хватает, чтобы пройти путь без скачивания. Сохраните как `subjects.py`:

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

Ни одного слова вопроса в заметке нет. Векторы вычислены во время поиска и теперь лежат в индексе.

| Член | Что это |
|---|---|
| `id` | всё, что влияет на векторы: программа, модель, её ревизия, префиксы. Векторы хранятся под ним. Если поменять вычисление, а `id` — нет, старые и новые векторы будут сравниваться, и никто этого не заметит |
| `dim` | длина вектора или `None`, пока неизвестна |
| `max_tokens` | более длинные тексты обрезаются до того, как дойдут до вас |
| `pace` | примерные секунды на один фрагмент, пока машину не замерили, или `None` |
| `embed_documents(texts)`, `embed_query(text)` | по вектору на каждый текст; вектор вопроса. Многим моделям нужны разные префиксы |

Имя в `embedders` — значение настройки `search.semantic`. Пример заменил `local`, поэтому больше ничего менять не пришлось. Новое имя нужно ещё разрешить в `_SEMANTIC` в `flowkit/kernel/config.py`, иначе `flowkit config` его отвергнет.

**Если ваш эмбеддер отправляет тексты наружу,** он должен сначала проверить `context.config.external` и, если там не true, поднять `KernelError("external_not_allowed", …)`. Ядро не видит, что ваш код делает с текстом, так что эта проверка на вас: [когда текст заметки может покинуть машину](../contracts/note-texts-leaving.md). Как это сделано, видно в `HttpEmbedder` в `embedders.py`, ключ там берётся из секрета.

Модель, долго загружающаяся, кладётся в `context.kept.get(key, load)`, чтобы сервер MCP загружал её один раз: [что процесс хранит между двумя командами](../architecture/long-lived-processes.md).

## Локальная модель без кода

ONNX-модели, превращающей текст в вектор, нужна только запись в `PRESETS` в `flowkit/kernel/search/models.py`. Ключ записи — значение `search.model`. Вот запись самой маленькой из поставляемых моделей:

```python
E5_SMALL = LocalModel(
    name="intfloat/multilingual-e5-small", revision=_E5_REVISION,
    url=_hub("Xenova/multilingual-e5-small", _E5_REVISION), licence="MIT", megabytes=136,
    files={"tokenizer.json": "0b44…4c39", …},  # shortened here
    weights="onnx/model_quantized.onnx", max_tokens=512, dim=384, pooling="mean", pace=0.024,
    query_prefix="query: ", document_prefix="passage: ")
```

- `revision` — полное имя коммита, не ветка, и `url` его содержит. Тогда другие скачают ровно то, что проверяли.
- `files` перечисляет каждый файл с его SHA-256, включая `tokenizer.json`. Файл с другим содержимым отвергается.
- `pooling` говорит, как из выхода получается вектор: `mean` всех токенов, `first` токен или `ready`, если у графа есть выход `sentence_embedding`. Это свойство описания модели; неверное значение ошибки не даёт, только плохие результаты.
- `pace` измеряется: секунды на один фрагмент.
- Файлы должен мочь скачать кто угодно без учётной записи, а лицензия должна это разрешать.

Два ограничения: тексты проходят через модель по одному, и читается только формат токенизатора `tokenizer.json`.

Сделать эмбеддер постоянным: [те же шаги, что для способа поиска](replace-search-part.md#сделать-постоянным).
