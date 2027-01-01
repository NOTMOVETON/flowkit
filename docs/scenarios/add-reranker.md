# Как заменить вторую модель внимательного поиска?

Напишите класс с методом `scores` и положите фабрику в `kernel.search_parts.reranker`. Вторая модель (reranker) перечитывает лучшие находки: она получает вопрос и до 20 текстов и возвращает по числу на каждый: чем больше, тем лучше. Спрашивают её только с `--careful`.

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
## Пример

Настоящая модель для примера не нужна: этот класс просто предпочитает короткие тексты. Сохраните как `short.py`:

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

У камеры самый короткий заголовок, и она поднимается. Захват остаётся первым, хотя второй модели нравится меньше всех: прежний порядок весит столько же, сколько новый.

## Что ещё задать

Тексты обрезаются по `max_tokens` из `kernel.search_parts.reranker_model`; задайте и его, если ваша модель читает больше или меньше. `flowkit fetch-model --reranker` скачивает названные там файлы.

Сделать замену постоянной: [те же шаги, что для способа поиска](replace-search-part.md#сделать-постоянным).
