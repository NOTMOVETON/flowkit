# Что поручение гарантирует заказчику и исполнителю?

Поручение — запись, которая связывает один навык, одну постановку и две сессии: **заказчика**, который создал поручение и получит результат, и **исполнителя**, который делает работу. FlowKit гарантирует: постановка проходит контракт входа ещё до начала, исполняет поручение не больше одной сессии, результат проходит контракт результата, прежде чем заказчик увидит `completed`, и никто не продолжает с изменившимся навыком. Агентов FlowKit не запускает и о качестве результата не судит.

```mermaid
sequenceDiagram
  participant o as Заказчик
  participant f as FlowKit
  participant e as Исполнитель
  o->>f: assignments.create
  f-->>o: id
  o->>e: задание с id
  e->>f: open --assignment id
  f-->>e: навык и постановка
  e->>f: assignments.complete
  o->>f: assignments.get
  f-->>o: результат
```

Передача `id` исполнителю и запуск субагента — дело среды агента, не FlowKit.

Кто может исполнять поручение — [отдельная гарантия](assignment-executor.md), шаги до результата и изменения навыка — [другая](assignment-states.md). Зачем вообще поручение, сказано в [понятии о поручении](../concepts/assignment.md), весь путь — в [сценарии о субагенте](../scenarios/hand-work-to-subagent.md), что получает исполнитель — в [заметке о его текстах](delegated-context.md).

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
flowkit set robotics.reading works.kalman title="Прочитать про фильтр Калмана"
-->

## Создание

<!-- run -->
```sh
flowkit assignments.create robotics.reading.read --delegate --work kalman --request-id read-kalman \
  --inputs '{source: "https://example.org/kalman", question: "Когда фильтр расходится?"}' \
  --instructions "Не больше страницы."
```

<!-- output -->
```
...
address: robotics.reading.read
instance: robotics.reading
extension: reading-list@1.0.0
work: kalman
instructions: Не больше страницы.
owner_session: reader
session: null
parent_id: null
delegated: true
claimed: false
inputs:
  source: https://example.org/kalman
  question: Когда фильтр расходится?
status: open
revision: 1
```

`id` в первой строке здесь не показан.

| Аргумент | Смысл |
|---|---|
| адрес | Навык `<instance>.<skill>`, маршрут за ним или `ext:<extension>.<skill>` |
| `--inputs`, обязателен | Постановка. Проверяется полностью уже сейчас, с настройками и системными полями: `schema_validation`, `system_input`, `unknown_note` |
| `--request-id`, обязателен | Ключ запроса, как у [операции](operation-conflicts.md): при повторе вернётся то же поручение с `replayed: true`, а не второе. Ключ действует в пределах сессии |
| `--delegate` | Исполнитель — кто первым откроет поручение |
| `--child-session <key>` | Исполнитель — сессия с этим ключом, если он известен заранее. Вместе с `--delegate` нельзя (`invalid_request`) |
| `--work <name>` | Живая работа экземпляра навыка. Проверяется сейчас (`unknown_work`, `work_closed`), а `active` становится, когда исполнитель откроет поручение |
| `--instructions` | Текст только для этого поручения; он стоит выше всех других текстов навыка |
| `--from <instance>` | Экземпляр, для которого вызывается навык; он должен видеть расширение (`not_visible`) |
| `--parent-id <id>` | Поручение, которое эта сессия сама исполняет и для которого нужен результат |

Без `--delegate` и `--child-session` поручение принадлежит этой сессии с обеих сторон. Это полезно, когда нужны проверка результата и запись, переживающая потерю контекста. Если что-то отклонено, ничего не сохраняется и ключ запроса остаётся свободным.

## Запись

Её возвращает `create` и показывают остальные команды.

| Поле | Смысл |
|---|---|
| `id` | 32 шестнадцатеричные цифры, случайные |
| `address`, `instance`, `extension` | Навык по адресу, каким его назвали; у `ext:` `instance` равен `null` |
| `from`, `work`, `instructions` | Как передано; без этих аргументов полей нет |
| `owner_session`, `session` | Ключи заказчика и исполнителя; `session` равен `null`, пока поручение никто не занял |
| `parent_id` | Поручение уровнем выше или `null` |
| `delegated` | Исполнитель — другая сессия |
| `claimed` | Только после `--delegate`: есть ли исполнитель |
| `inputs` | Постановка, как её передали |
| `status`, `revision` | См. [состояния](assignment-states.md). `revision` начинается с 1 и растёт на 1 с каждой сменой статуса |
| `attachments` | Переданные файлы, если есть |
| `outputs`, `problem` | Результат или чья-то претензия, если есть |

## Файлы в постановке

Поле контракта входа может просить файл: объект ровно с одним полем `file` или `path`, значение которого — путь от корня проекта ([файлы контрактов](contract-files.md)).

| | `file` | `path` |
|---|---|---|
| Содержимое | Копируется при создании или исправлении поручения | Читается каждый раз, когда спрашивают |
| Годится | Для черновика, который не должен меняться под исполнителем | Для файла, который обе стороны видят как есть |

Исполнитель читает файл командой `flowkit assignments.attachment <id> <pointer>`; указатель стоит в `attachments` записи, например `/draft`. Длинный файл приходит частями: `--offset` от 0, `--limit` от 1 до 65 536 символов, по умолчанию 8 192. В ответе `content` и `next_offset`, равный `null` в конце.

| Условие | Иначе |
|---|---|
| Обычный файл внутри проекта, без символических ссылок по пути и без второй жёсткой ссылки | `invalid_path` |
| Не в `.git`, `.flowkit` и `.secrets` | `invalid_attachment` |
| Текст UTF-8 не больше 8 МиБ | `invalid_utf8`, `file_too_large` |
| Файл есть | `missing_file` |
| Указатель называет приложенный файл | `attachment_not_found` |

Для `path` условия проверяются при каждом чтении. Если в `create` или `correct` отклонён один файл, отклоняется вся команда, а прежние копии остаются.

## Где хранится

Поручения, их файлы и квитанции запросов лежат в `.flowkit/store.sqlite3` проекта, только на этой машине и без срока. В git они не попадают и удаляются вместе с `.flowkit/`. То, что должно остаться, кладут в заметку или работу: поручение — только путь к этому.
