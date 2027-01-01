# Как `open` собирает и проверяет постановку навыка?

Постановка складывается из значений заказчика, системных полей и настроек экземпляра и расширения. Значение берётся из первого источника, который его даёт. С `--inputs` собранная постановка должна пройти контракт, иначе `open` отказывает и не отдаёт инструкций. Без `--inputs` это взгляд на навык: ничего не проверяется.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
printf '# Датчик тока\n\nПоказания запаздывают на 5 мс.\n' > robotics/sensor.md
flowkit register robotics sensor.md
-->

## Кто что сказал

```mermaid
flowchart TB
  caller["1. Заказчик: --inputs"] --> brief["Постановка"]
  system["2. FlowKit: поля system"] --> brief
  inst["3. Настройки экземпляра"] --> brief
  default["4. Настройки расширения"] --> brief
  brief --> check{"Есть --inputs?"}
  check -->|"нет"| look["Взгляд на навык"]
  check -->|"да"| valid{"Проходит контракт?"}
  valid -->|"нет"| refuse["Отказ без инструкций"]
  valid -->|"да"| text["Текст навыка"]
```

Номера показывают, что чему уступает. Заголовки в разделе «Brief» называют источник каждого значения:

| Заголовок | Откуда | Кто может изменить |
|---|---|---|
| From the caller | `--inputs` | Заказчик |
| Filled by FlowKit | Поля под `system` в контракте, например `folder` и `mode` | Никто; передать такое поле нельзя |
| Settings of the instance | Поля под `settings`, значение которых стоит в `instance.yaml` | Заказчик для этого вызова, `flowkit settings` для всех |
| Default settings of the extension | Поля под `settings` со значением по умолчанию из расширения | Заказчик или экземпляр |

Системное поле, для которого в этом проекте нет значения (например, `caller.project.code`, когда ни один экземпляр не вызывает), не показывается. Если контракт его требует, вызов отклоняется с `missing_system_value`. `mode` равен `human` для навыка, который сессия открывает сама, и `agent`, если он открыт через [поручение](assignments.md).

Подстановки `{{task.<field>}}` в инструкциях заполняются из этой постановки. Поле, которого никто не дал, оставляет в тексте `[task.<field> not supplied]`, и пробел виден. Значение вставляется один раз и как данные: `{{…}}` внутри него остаётся как есть, а нетекстовое значение или текст с переносами строк или обратными кавычками записывается в JSON.

## С постановкой и без неё

Без `--inputs` вызов — это взгляд на навык, а не дело. Постановка называет, чего не хватает:

<!-- run -->
```sh
flowkit open robotics.reading.read | grep 'not supplied'
```

<!-- output -->
```
Required and not supplied yet: `source`.
```

С `--inputs`, даже пустым `{}`, постановка должна пройти контракт. Граница проходит здесь: `--inputs '{}'` — это дело без источника, и оно отклоняется.

<!-- run: fails -->
```sh
flowkit open robotics.reading.read --inputs '{question: "Какая задержка?"}'
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'robotics.reading.read inputs: ''source'' is a required property'
  details:
    label: robotics.reading.read inputs
    pointer: ''
    constraint: required
```

## Ссылки на заметки

Поле контракта с `format: reference` (текст или элементы списка) должно называть зарегистрированную заметку. Имя без адреса ищется в вызывающем экземпляре (`--from`), а без него — в экземпляре навыка.

<!-- run: fails -->
```sh
flowkit open robotics.reading.read --inputs '{source: "Статья", known: [sensor]}'
```

<!-- output -->
```
error:
  code: unknown_note
  message: 'known: robotics.reading has no note ''sensor'' in its map.'
  details:
    field: known
    reference: sensor
```

Здесь верно `robotics:sensor`: заметка принадлежит `robotics`. Ссылка с редакцией принимается до текущей редакции включительно; старый текст при этом хранить не нужно. Имя в обычном текстовом поле не проверяется вообще, на что бы оно ни было похоже.

## Отказы при открытии навыка

Отклонённый `open` не даёт текста, не начинает работу и ничего не меняет в том, что сессия уже получила. После исправления тот же вызов можно повторить.

| Код | Когда |
|---|---|
| `schema_validation` | Значение нарушает контракт, нет обязательного поля, есть неизвестное поле или не передано то, что требует маршрут. `pointer` называет место |
| `system_input` | Передано поле, которое заполняет FlowKit; `fields` называет его |
| `missing_system_value` | Контракт требует системное поле, а у проекта нет для него значения. Заказчик тут не поможет: нужно дополнить факты экземпляра |
| `invalid_note_reference`, `unknown_note` | Ссылка записана неверно или такой зарегистрированной заметки нет |
| `unknown_skill`, `skill_disabled` | Адрес не называет ни навык, ни маршрут (`known` перечисляет их), или экземпляр выключил навык |
| `invalid_use` | Маршрут требует поле, которого у навыка нет |
| `not_visible` | Навык принадлежит расширению, которое вызывающий экземпляр [не видит](visibility.md) |
| `broken_instance`, `unknown_instance` | Экземпляр отключён или такого адреса нет |
| `route_cycle`, `route_limit` | Маршруты возвращаются туда, откуда начались, или их слишком много подряд |
| `unknown_work`, `work_closed`, `blocked` | Работы нет, она закрыта или ждёт другие |
| `context_overflow` | Ответ больше `--limit-bytes` или бюджет слишком мал для чего бы то ни было |

Общие отказы `open` перечислены в [заметке об открытии](open-effects.md).

## Как заметить нарушение

Нарушение — переданное системное поле подействовало, или постановка, не проходящая контракт, привела к выдаче инструкций.
