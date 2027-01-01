# Как изменить поведение расширения в одном экземпляре?

Значение, которое автор расширения оставил открытым, — это настройка: `flowkit settings <instance> <name> <value>`. Всё остальное пишут в `instance.yaml` экземпляра: свои правила, добавки к навыку, другой текст вместо его именованной части, выключенный навык. Файл проверяют командой `flowkit rules <instance> --check`. Само расширение не меняется, и другие его экземпляры работают по-прежнему.

Обычно это вы вместе с агентом: такие вещи агент меняет только после вашего согласия. Пример: список чтения `robotics.reading`, подключённый из примера `reading-list`, должен писать короткие конспекты по-русски с номерами страниц, а постановки там никто не формулирует (навык `frame` не нужен). Начинаем с экземпляра, каким его создал `connect`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
-->

## Задайте настройку

<!-- run -->
```sh
flowkit settings robotics.reading
flowkit settings robotics.reading length short
```

<!-- output -->
```
address: robotics.reading
settings:
  length:
    defaults:
      read: normal
address: robotics.reading
settings:
  length:
    value: short
    defaults:
      read: normal
```

Первый вызов перечисляет настройки и значение по умолчанию у каждого навыка, второй сохраняет значение. Оно пишется в `instance.yaml` (комментарии в файле остаются), и его получает каждый навык, объявивший эту настройку.

Имя, которого не объявляет ни один навык, отклоняется с `unknown_setting` и списком известных, а недопустимое значение — с `schema_validation`:

<!-- run: fails -->
```sh
flowkit settings robotics.reading length huge
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'setting length: ''huge'' is not one of [''short'', ''normal'', ''long'']'
...
```

## Остальное напишите в instance.yaml

Вы или агент правите файл как обычный:

<!-- file: robotics/reading/instance.yaml -->
```yaml
format: 1
extension: reading-list
description: Что прочитать по робототехнике
rules: Пиши конспекты по-русски.
settings:
  length: short
skills:
  read:
    add: Указывай страницу для каждой цифры.
    replace:
      summary_form: {text: "Три предложения: ответ, основание, чего не хватает."}
  frame: false
```

На схеме — куда попадает каждая из этих строк:

```mermaid
flowchart LR
    rules["rules"] --> entry["Вводный текст экземпляра"]
    add["skills.read.add"] --> end_["Конец инструкций read"]
    repl["skills.read.replace"] --> part["Именованная часть<br/>инструкций read"]
    off["skills.frame: false"] --> closed["frame здесь не открывается"]
```

| Строка | Что делает |
|---|---|
| `rules` | Правило для всех навыков. Стоит во вводном тексте экземпляра, который сессия получает вместе с первым открытым здесь навыком |
| `skills.read.add` | Правило только для навыка `read`, в конце его инструкций |
| `skills.read.replace` | Другой текст вместо именованной части инструкций `read` |
| `skills.frame: false` | Навык `frame` здесь открыть нельзя |

Тем же файлом можно добавить навык из другого расширения, выключить часть состояния, добавить типы заметок и выбрать, какие другие расширения видны: [все поля](../contracts/instance-yaml.md).

`replace` принимает имена частей, из которых собран навык. На неверное имя `--check` отвечает `invalid_replacement` и перечисляет в `used` имена, которые есть.

## Проверьте и посмотрите на результат

<!-- run -->
```sh
flowkit rules robotics.reading --check
flowkit rules robotics.reading
```

<!-- output -->
```
instance: robotics.reading
file: /home/you/wiki/robotics/reading/instance.yaml
valid: true
problems: []
...
settings:
  length:
    value: short
    from: instance.yaml
    defaults:
      read: normal
...
skills:
  frame:
    enabled: false
    from: instance.yaml
...
rules:
  text: Пиши конспекты по-русски.
  from: instance.yaml
```

`--check` перечисляет всё, что в файле не так. Без него `rules` показывает, что сейчас действует и откуда взята каждая часть: `instance.yaml`, `extension` или `default`, когда ни тот ни другой ничего не говорят.

Изменение действует со следующего открытия навыка или экземпляра. Агент, открывший их раньше, открывает снова, чтобы получить новые тексты. Поручение, созданное до изменения, выполнить уже нельзя (`assignment_changed`): [создайте новое](hand-work-to-subagent.md).

<!-- run -->
```sh
flowkit open robotics.reading | sed -n '/^## Rules of/,/^## Folders/p'
```

<!-- output -->
```
## Rules of `robotics.reading`

Пиши конспекты по-русски.

## Folders
```

<!-- run: fails -->
```sh
flowkit open robotics.reading.frame
```

<!-- output -->
```
error:
  code: skill_disabled
  message: The skill frame is switched off in robotics.reading.
...
```

Цель достигнута: `flowkit open robotics.reading.read` теперь даёт инструкции с короткой длиной, с вашим предложением вместо прежней формы конспекта и с правилом о страницах в конце. Правило о языке стоит выше, во вводном тексте. Ошибка в файле выключает весь экземпляр, чтобы ни один агент не работал по половине ваших правил. Заметки, карта и состояние при этом не трогаются, а исправленный файл сразу возвращает экземпляр: [как найти и исправить ошибку](repair-project.md).

Чтобы снять настройку, удалите её, и снова будет действовать значение расширения:

<!-- run -->
```sh
flowkit settings robotics.reading length --unset
```

<!-- output -->
```
address: robotics.reading
settings:
  length:
    defaults:
      read: normal
```

Если `rules --check` даёт `invalid_path` для файла правил, посмотрите, куда ведёт путь из `instance.yaml`. Для пути в служебную папку вроде `.flowkit` вынесите предназначенный для агентов текст в обычный файл, например `rules.md` рядом с `instance.yaml`. Укажите `rules: {file: rules.md}` и повторите проверку. [Какие пути закрыты](../contracts/paths.md#пути-которые-не-открывает-никакое-разрешение).

## Чего экземпляр изменить не может

Что навык принимает и возвращает, смысл типов и связей и код операций остаются такими, как в расширении. Поэтому для всех, кто его вызывает, навык один и тот же. Когда тексты расходятся, побеждает поздний: инструкции расширения, затем добавка вызывающего навыка для маршрута, затем правила экземпляра и его репозитория, затем указания конкретного поручения ([какой текст главнее](../contracts/local-rules.md)).

Правила могут и передвинуть границу между тем, что агент делает сам, и тем, о чём спрашивает, например `rules: Закрывать работы только после моего согласия.` Но отдать агенту то, [что разрешает только человек](../concepts/who-decides.md), они не могут. Правила экземпляра не доходят до [вложенных в него экземпляров](../concepts/nested-instance.md).
