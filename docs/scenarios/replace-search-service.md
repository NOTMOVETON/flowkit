# Как заменить весь поиск своим?

Если ни индекс, ни фрагменты под вашу идею не подходят, замените сервис целиком: `kernel.services.search`. У него четыре метода, `search`, `follow`, `status` и `update`, они описаны в `SearchService` в `flowkit/kernel/search/api.py`.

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
## Пример: поиск точной строки без индекса

Сохраните как `plain.py`:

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

Он по-прежнему читает зарегистрированные документы всех источников, поэтому закрытые работы находятся с `--archive`, а незарегистрированная правка не видна.

## За что отвечает настоящий сервис

Он обязан соблюдать область, типы, папки и видимость из `Request`. Для поиска по умолчанию это делает `scope_of` в `scope.py`, а сервис вне этой области кода должен сделать сам: заметка невидимого экземпляра не должна попасть в ответ.

Сделать сервис постоянным: [те же шаги, что для способа поиска](replace-search-part.md#сделать-постоянным), только называют его в `default_services()` в `flowkit/kernel/api.py`.
