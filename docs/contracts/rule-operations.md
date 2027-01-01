# Что происходит, когда правило на изменение запускает операцию?

Операция получает, что именно изменилось, и работает, не блокируя проект. Заметки, которые она честно назвала своими и которые до неё были чистыми, FlowKit регистрирует сам. Всё, что операция записала, не запускает ни одного правила, поэтому она не может запустить себя или другое правило по кругу.

Когда правило срабатывает и сколько раз идёт операция, описано в [событиях правил](rule-triggers.md).

Если операция меняет несколько частей состояния, они записываются с тем же [откатом при ошибке записи](operation-failure.md#сбой-записи-состояния), что и у обычного вызова.

## Вход и условия

Операция получает входы `path`, `id`, `event` и `edition` с теми же значениями, что и в `effects`. Поля из [системных источников и настроек](../concepts/brief.md) заполняются как при обычном вызове.

До вызова FlowKit сверяет имена входов. Контракт должен принимать все четыре поля. Другие обязательные поля допустимы, если их заполняет системный источник или настройка. В полной схеме с `patternProperties` допустимость переданных имён проверяется при вызове.

- У правила типа из расширения несовместимый контракт даёт `invalid_manifest` при `validate` или `install`.
- У правила типа из `instance.yaml` несовместимость показывает [`rules --check`](local-rules-check.md).
- У правила заметки или папки несовместимость отклоняет [`describe`](describe-and-forget.md). После ручной правки карты её показывает [`problems`](problems.md).

Значения входов проверяются при вызове операции. Если они нарушают контракт, эффект содержит `problem` с кодом `schema_validation`. [Испытайте правило на заметке.](../scenarios/run-operation-on-change.md)

Коду нужно [разрешение человека](code-approval.md), как любой операции. Пока он работает, проект не заблокирован: другие читают, регистрируют и меняют состояние. То, что операция возвращает для состояния, [объединяется с их изменениями](operation-conflicts.md). Если обе стороны изменили одно поле, из результата операции ничего не сохраняется, а проблема — `state_changed`.

```mermaid
sequenceDiagram
    participant c as Команда
    participant k as Ядро
    participant op as Операция
    c->>k: Зарегистрировать правку
    k->>k: Новая редакция в карте
    k->>op: path, id, event, edition
    Note over k,op: Проект не заблокирован
    op-->>k: result, files
    k->>k: Сохранить состояние и разобрать файлы
    k-->>c: Ответ с effects
```

Схема показывает обычный случай: заметка уже зарегистрирована, когда операция только начинает работу. При событии `found` порядок тот же, но новой редакции нет.

## Файлы, которые операция записала

Записанные файлы операция называет в поле `files` своего ответа, относительно папки экземпляра. После её конца FlowKit сравнивает каждый файл, который является или может быть заметкой, с тем, каким он был до запуска:

| Изменённый файл | Что происходит | В эффекте |
|---|---|---|
| Назван, это зарегистрированная заметка без незарегистрированных правок до запуска, и его текст всё тот же, что сразу после конца | Регистрируется новой редакцией, правило не срабатывает | `registered` |
| Назван и не менялся после конца, но он новый или до запуска имел незарегистрированную правку | Остаётся незарегистрированным. Для этого самого текста правило не сработает ни сейчас, ни при регистрации | `unregistered` |
| Не назван или сохранён кем-то после конца запуска | Не трогается и обрабатывается как любая правка: правило сработает при следующей проверке | `changed_meanwhile` |

Новый файл оставляют агенту, потому что ему нужны тип и описание. Неназванный файл может оказаться работой того, кто правил в тот же момент, поэтому FlowKit никогда не приписывает его операции. Названный файл, которого нет, пропускается.

Зарегистрированная так заметка получает новую редакцию, и [зависящие от неё заметки](dependents.md) получают уведомление. Привязанные сессии отдельного сообщения о ней не получают: она названа в эффекте той заметки, чьё правило сработало.

## Пример

Операция `refresh` ведёт список обзоров в `Список.md`, а запускает её папка `обзоры`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
E=extensions/index; mkdir -p $E/instructions $E/contracts $E/operations
cat > $E/extension.yaml <<'END'
format: 2
id: index
version: 1.0.0
description: Keep a list of the reviews
requires: {core: ">=1.0"}
entry: order
assemblies:
  order: {file: instructions/order.md}
skills:
  review: {description: Write a review, instructions: [order]}
operations:
  refresh:
    description: Write the list of reviews again
    inputs: contracts/change.yaml
    outputs: contracts/count.yaml
    handler: operations/refresh.py
END
echo "Write reviews into the folder обзоры." > $E/instructions/order.md
-->

<!-- file: extensions/index/contracts/change.yaml -->
```yaml
required: [path, id, event, edition]
properties:
  path: The file that changed
  id: The note
  event: What happened
  edition: {type: integer, description: The edition of the note}
```

<!-- file: extensions/index/contracts/count.yaml -->
```yaml
properties:
  reviews: {type: integer, description: How many reviews there are}
```

<!-- file: extensions/index/operations/refresh.py -->
```python
import json, pathlib, sys

request = json.load(sys.stdin)
folder = pathlib.Path(request["system"]["folder"])
names = sorted(file.stem for file in (folder / "обзоры").glob("*.md"))
(folder / "Список.md").write_text("# Обзоры\n\n" + "".join(f"- {name}\n" for name in names), encoding="utf-8")
json.dump({"result": {"reviews": len(names)}, "files": ["Список.md"]}, sys.stdout)
```

<!-- setup
flowkit approve --path extensions/index
flowkit connect ./extensions/index reviews
mkdir reviews/обзоры
flowkit describe reviews обзоры --about "Обзоры" --on-change '{operation: refresh}'
-->

Первый обзор заставляет операцию создать список. Новый файл за агента не регистрируется:

<!-- run -->
```sh
echo "# Обзор DDS" > "reviews/обзоры/Обзор DDS.md"
flowkit register reviews "обзоры/Обзор DDS.md"
```

<!-- output -->
```
instance: reviews
notes:
- status: new
  path: обзоры/Обзор DDS.md
  id: обзор-dds
  type: note
  edition: 1
effects:
- instance: reviews
  path: обзоры/Обзор DDS.md
  id: обзор-dds
  event: new
  edition: 1
  action: operation
  operation: refresh
  result:
    reviews: 1
  unregistered:
  - Список.md
```

Когда список уже стал заметкой, операция сама держит его свежим:

<!-- run -->
```sh
flowkit register reviews Список.md
echo "# Обзор CAN" > "reviews/обзоры/Обзор CAN.md"
flowkit register reviews "обзоры/Обзор CAN.md"
```

<!-- output -->
```
...
  result:
    reviews: 2
  registered:
  - Список.md
```

Если операция падает, заметка всё равно регистрируется:

<!-- run -->
```sh
echo "raise SystemExit('нет места')" > extensions/index/operations/refresh.py
echo "Шина на 1 Мбит/с." >> "reviews/обзоры/Обзор CAN.md"
flowkit register reviews "обзоры/Обзор CAN.md"
```

<!-- output -->
```
instance: reviews
notes:
- status: changed
...
  edition: 2
effects:
...
  operation: refresh
  problem:
    code: handler_failed
...
```

## Что показало бы нарушение

- Запуск сам регистрирует новый `Список.md`, и для него срабатывает своё правило.
- Другая сессия сохранила заметку, пока шла операция, и у заметки новая редакция, хотя операция её не называла.
