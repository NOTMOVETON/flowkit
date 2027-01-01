# Что написано в отчёте о событии?

Каждое событие несёт отчёт, один и тот же для всех сессий. В нём всегда есть `instance`, `changed: true` и `text` — сообщение агенту словами. `urgent: true` добавлено, если так сказано в правиле или у работы. Остальные поля зависят от вида. Ответ, который доставляет отчёты, кончается абзацем о том, что с ними делать.

## Отчёт о заметке

| Поле | Значение |
|---|---|
| `id`, `path` | Заметка и её путь после события |
| `edition` | Зарегистрированная редакция после события |
| `registered` | `false`, если правки нет в карте или файл пропал |
| `diff` | Unified diff с прежним зарегистрированным текстом. `null`, если файл новый или пропал, больше 16 МиБ, не в UTF-8, его уже сохранили снова или на этой машине нет копии прежнего текста. Пусто при переносе |
| `effects` | Что дало правило на изменение, [в его форме](rule-effects.md); `[]`, если ничего не сработало |
| `watched` | `true`, если на заметку действует правило. Также `true` у материала без правила, новый текст которого зарегистрировала команда |
| `new` | `true` у впервые зарегистрированной заметки |
| `previous_path` | Прежний путь, при переносе без правки |
| `missing` | `true`, если файла нет |
| `dependents` | Заметки, которые на неё ссылаются: `note`, `relation`, а у закреплённой ссылки `pinned` с редакцией |

О переносе без правки сообщают, хотя правило на него не срабатывает. Если файл при этом ещё и правили, это выглядит как изменение, а в эффекте стоит `event` со значением `moved`.

## Отчёт о новом файле

| Поле | Значение |
|---|---|
| `path` | От папки экземпляра |
| `new` | `true` |
| `registered` | `false` |

`id` нет: это ещё не заметка. Текст кончается подсказкой папки. Операция из правила папки сейчас не запускается; она запустится, когда файл зарегистрируют.

О таком файле говорят один раз, по пути. Другой текст в нём до регистрации — не новость. Регистрация тоже не новость, кто бы её ни сделал. Если файл удалить, а потом появится новый с тем же именем, о нём скажут снова — при условии, что между этим кто-то посмотрел.

## Отчёт о работе

| Поле | Значение |
|---|---|
| `work` | `<part>.<name>`, например `works.привод` |
| `event` | `new`, `changed`, `closed` или `gone` |
| `status` | Статус после события; у `closed` это `done` или `cancelled`, у `gone` — последний |
| `fields` | Только у `changed`: все изменившиеся поля с новыми значениями; `null` у очищенного |

`closed` значит, что работа теперь в [архиве](work-closing.md), и в тексте есть итог. `gone` значит, что запись исчезла без этого, например её удалили из файла. Переоткрытая работа снова `new`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit follow robotics
flowkit --session mail set robotics works.привод title="Узнать срок привода" question="Когда он приедет?"
flowkit changed robotics/state/works.yaml
-->

<!-- run -->
```sh
flowkit --session mail set robotics works.привод now="Жду ответа поставщика"
flowkit --session mail set robotics works.привод status=done outcome="Приедет 12 января"
flowkit --json changed robotics/state/works.yaml | python3 -m json.tool --no-ensure-ascii
```

<!-- output -->
```
...
    "reports": [
        {
            "instance": "robotics",
            "work": "works.привод",
            "event": "changed",
            "changed": true,
            "status": "open",
            "fields": {
                "now": "Жду ответа поставщика"
            },
            "text": "Work `works.привод` of `robotics` (Узнать срок привода) changed.\n- now: Жду ответа поставщика"
        },
        {
            "instance": "robotics",
            "work": "works.привод",
            "event": "closed",
            "changed": true,
            "status": "done",
            "text": "Work `works.привод` of `robotics` (Узнать срок привода) is done: Приедет 12 января"
        }
    ],
...
```

## Чем кончается сообщение

В ответе стоят тексты всех отчётов, старые первыми, а за ними отдельный абзац:

> If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.

Если хоть один отчёт срочный, абзац другой. Второе предложение стоит в нём только тогда, когда есть и несрочные:

> This is urgent, handle it now: `robotics:авария`. Tell the person about the rest in one line.

Срочное — то, что покрывает правило на изменение с `urgent: true`, и работа с [`urgent: true`](work-queue.md#очередь-и-срочность). Больше срочность ничего не меняет: такое событие не доставляется раньше, не хранится дольше и не повторяется.

<!-- run -->
```sh
flowkit --session mail set robotics works.авария title="Рука не останавливается" urgent=true
flowkit --session mail set robotics works.смазка title="Заказать смазку"
flowkit changed robotics/state/works.yaml
```

<!-- output -->
```
Work `works.авария` of `robotics` (Рука не останавливается) is new.
- status: open
- urgent: true

Work `works.смазка` of `robotics` (Заказать смазку) is new.
- status: open

This is urgent, handle it now: `works.авария` of `robotics`. Tell the person about the rest in one line.
```

## Что сокращается

Обёртка, которой приходится укорачивать сообщение, сохраняет последний абзац. В тексте не больше 80 строк разницы, дальше сказано, сколько строк не показано. Итог, поле работы и подобные значения — не длиннее 1000 знаков. Поля `diff` и `fields` в отчёте полные.

Нарушение видно, если сообщение со срочным отчётом кончается словами «go on with your current task».

Кому и когда приходят отчёты — в заметке о [событиях](events.md).
