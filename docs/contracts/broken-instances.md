# Что происходит с проектом, когда один экземпляр сломан?

Отключается только он. Проект, остальные экземпляры и их команды работают дальше. FlowKit загружает каждый экземпляр сам по себе. Тот, что не загрузился, перечисляется вместе с причиной, и любая команда к нему отвечает `broken_instance` с той же причиной, пока её не устранят. Включать обратно ничего не надо: следующая команда загружает экземпляр заново.

```mermaid
flowchart TD
    p["Команда читает<br/>flowkit.yaml"] -- "ошибка в нём самом" --> stop["Не работает весь проект"]
    p --> l["Каждый экземпляр<br/>загружается отдельно"]
    l -- "загрузился" --> ok["Работает"]
    l -- "не загрузился" --> br["Сломан: причина видна,<br/>команды отказывают"]
```

Причины и починка — в [причинах поломки](broken-instance-reasons.md). Какая ошибка останавливает весь проект, а какая только отдельные команды, сказано [здесь](project-errors.md).

## Как это видно

В этом проекте владелец ошибся в названии поля в `instance.yaml` у `robotics.arm`:

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect core robotics >/dev/null
flowkit connect core robotics/arm >/dev/null
flowkit connect reading-list robotics/reading >/dev/null
echo "# Привод" > robotics/arm/drive.md
echo "# DDS" > robotics/dds.md
flowkit register robotics.arm . >/dev/null
flowkit register robotics . >/dev/null
flowkit link robotics dds about robotics.arm:drive >/dev/null
-->
<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
ruls: Все величины в СИ.
```

<!-- run -->
```sh
flowkit status
```

<!-- output -->
```
root: /home/you/wiki
approved: true
...
instances:
- address: robotics
...
- address: robotics.reading
...
broken:
- address: robotics.arm
  path: robotics/arm
  extension: null
  reason:
    code: invalid_fields
    message: 'Invalid fields in robotics/arm/instance.yaml: unknown ruls.'
...
counts:
  instances: 2
  broken: 1
  notices: 0
```

`extension` равен `null`, если файл не удалось прочитать настолько, чтобы узнать расширение. Во вводном тексте проекта экземпляр стоит в списке как disabled, поэтому агент видит это в начале сессии:

<!-- run -->
```sh
flowkit open
```

<!-- output -->
```
...
- `robotics.arm` — unknown extension — disabled: Invalid fields in robotics/arm/instance.yaml: unknown ruls.
...
```

Команда к этому экземпляру отказывает и ничего не меняет:

<!-- run: fails -->
```sh
flowkit open robotics.arm
```

<!-- output -->
```
error:
  code: broken_instance
  message: 'robotics.arm is disabled: Invalid fields in robotics/arm/instance.yaml: unknown ruls.'
  details:
    address: robotics.arm
    reason:
      code: invalid_fields
...
```

## Что работает, а что нет

| Работает | Отказывает или не учитывается |
|---|---|
| все команды к другим экземплярам, и к тем, что лежат внутри сломанного или вокруг него | все команды к сломанному, кроме тех, что в следующей таблице |
| ссылки на его заметки остаются в чужих картах; `links` показывает их с `problem: broken_instance`, а `problems` перечисляет | чтение его заметок по такой ссылке |
| нужная ему закреплённая редакция всё ещё хранится: пока какой-то экземпляр сломан, ни одна сохранённая редакция не удаляется | `search` его заметки пропускает |
| регистрация в экземпляре вокруг: папка сломанного остаётся его собственной | его события и правила на изменение |
| `forget`, новый `--id`, `relink` и передача заметок; ответ называет сломанный экземпляр в `not_checked` | исправление того, что называют его живые работы и маршруты |

Живые работы и их материалы остаются в своих файлах. По ним продолжают работать после починки экземпляра. Если тем временем заметки сменили адрес, проверьте материалы через [`problems`](problems.md) и исправьте их через [`relink`](relink.md) или [`set`](works.md).

Для самого сломанного экземпляра работают:

| Команда | Зачем |
|---|---|
| `rules <address> --check` | читает его файл как он есть сейчас и перечисляет всё неверное, а не только первую ошибку |
| `disconnect <address>` | убирает его из проекта; папка остаётся |
| `unfollow <address>` | сессия перестаёт за ним следить |
| `revoke-secret`, `service-disable` | человек всё ещё может забрать то, что разрешил |

<!-- run -->
```sh
flowkit links robotics dds
flowkit rules robotics.arm --check
```

<!-- output -->
```
instance: robotics
note: dds
outgoing:
- relation: about
  note: robotics.arm:drive
  problem: broken_instance
incoming: []
instance: robotics.arm
file: /home/you/wiki/robotics/arm/instance.yaml
valid: false
problems:
- code: invalid_fields
  message: 'Invalid fields in robotics/arm/instance.yaml: unknown ruls.'
...
```

## После исправления

Экземпляр возвращается вместе с заметками, ссылками и состоянием:

<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: core
rules: Все величины в СИ.
```

<!-- run -->
```sh
flowkit links robotics dds
```

<!-- output -->
```
instance: robotics
note: dds
outgoing:
- relation: about
  note: robotics.arm:drive
  type: note
  path: robotics/arm/drive.md
incoming: []
```

Почему граница проведена по экземпляру, объяснено в [решении об отключении одного экземпляра](../decisions/broken-instance-alone.md).
