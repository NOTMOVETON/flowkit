# Как изменить настройки пользователя и что при этом проверяется?

[`flowkit config`](../reference/commands/settings.md#config) показывает настройки из `config.yaml` и меняет по одной. Ключ пишут через точки. Команда только для человека: она работает в терминале, показывает старое и новое значение и ничего не меняет до ответа. Значение проверяется до вопроса, и неверное не попадает в файл.

Какие есть настройки, перечислено в [описании config.yaml](config-yaml.md).

## Изменение

<!-- run -->
```sh
flowkit config search.threads 2
flowkit config search.semantic off
flowkit config
```
<!-- output -->
```
Change your settings:
  setting: search.threads
  now: not set
  new: 2

Type yes to go on: yes
key: search.threads
value: 2
Change your settings:
  setting: search.semantic
  now: not set
  new: off

Type yes to go on: yes
key: search.semantic
value: 'off'
...
config:
  search:
    threads: 2
    semantic: 'off'
```

`--unset` вместо значения удаляет поле, и снова действует значение по умолчанию. Так же удаляется целая группа: `flowkit config search.http --unset`.

Когда изменение разрешает отправлять тексты заметок или меняет, куда они уходят, вопрос говорит это и называет адрес. Агент эти настройки менять не может, потому что они решают, что покидает машину. Подробнее в заметке [о командах для людей](human-commands.md).

## Неверное значение

<!-- run: fails -->
```sh
flowkit config search.semantic fast
```
<!-- output -->
```
error:
  code: schema_validation
  message: 'config/search/semantic: ''fast'' is not one of [''off'', ''local'', ''http'']'
  details:
    label: config
    pointer: /search/semantic
    constraint: enum
```

Файл остаётся как был. Можно править его и руками: следующая команда прочитает его. Когда `config` что-то меняет, ваши комментарии остаются, как описано в заметке [о YAML-файлах](yaml-files.md). Файл, который создаёт `config`, читаете и пишете только вы.

## Отказы

| Ошибка | Код |
|---|---|
| Неизвестное поле, значение другого рода, `threads` вне 1–256, пустой текст | `schema_validation` |
| Не YAML или пустой файл; `{}` разрешено | `invalid_yaml` |
| На месте файла ссылка или папка: по ссылке FlowKit здесь не идёт | `invalid_path` |

Когда неверен сам файл, сообщение называет его и поле или строку, а путь стоит в `details` как `source`. Значение, которое может оказаться ключом сервиса, не повторяется. Уже испорченный файл `flowkit config` починить не может, потому что сначала его читает. Исправьте его в редакторе:

<!-- setup
echo "serch: {semantic: local}" > "$FLOWKIT_HOME/config/config.yaml"
-->
<!-- run: fails -->
```sh
flowkit config search.semantic local
```
<!-- output -->
```
error:
  code: schema_validation
...
    pointer: ''
    constraint: additionalProperties
```

Сообщение, пропущенное выше из-за пути, такое:

> ~/.config/flowkit/config.yaml cannot be used. Additional properties are not allowed ('serch' was unexpected). A person has to correct this file in an editor; flowkit config can change it only after that.

Пока файл не исправлен, `config`, `search` и `index` не работают. Открытие экземпляров и навыков, заметки и работы идут дальше.

## Что ещё проверяется в новом значении

Если что-то из этого неверно, ничего не сохраняется:

| Ошибка | Код |
|---|---|
| `search.model` — имя, которого FlowKit не знает | `unknown_model` |
| `search.http.url` не годится для запроса: нужна схема `http` или `https`, хост и допустимый порт, если он задан. Не допускаются пробельные символы, имя и пароль. Символы вне ASCII в пути и запросе нужно кодировать. Имя секрета с ключом пишут в `key_secret` | `invalid_value` |

Что уже стояло в файле раньше, не судится. Поэтому неверное имя, вписанное руками, не мешает изменить другую настройку.

## Ошибки при подготовке поиска

При подготовке смыслового поиска FlowKit проверяет, можно ли использовать выбранную модель или сервис. Поиск по словам продолжается, а ответ `search` называет в `unavailable`, почему поиска по смыслу нет:

| Ошибка | Код в ответе |
|---|---|
| `model`, вписанное руками, — имя, которого FlowKit не знает | `unknown_model` |
| `semantic: http` без `external: true` | `external_not_allowed` |
| Нет `url` или `model` сервиса, вписанный руками `url` — не адрес, или ключ не найден | `embedding_not_configured` |

Если `flowkit config` запущен внутри разрешённого проекта, после изменения под `search` он показывает это сразу, в том же поле `unavailable`, даже когда `flowkit.yaml` проекта выключил поиск по смыслу. Верны ли адрес и ключ, видно только при обращении к сервису: `embedding_failed`.

Для внешнего сервиса `unavailable` показывает [первое препятствие](note-texts-leaving.md#запасным-путём-сервис-не-бывает). Имя локальной модели, которое задал проект, можно [проверить командой `status`](search-model-choice.md#имя-модели-в-файле-проекта) без поиска.
