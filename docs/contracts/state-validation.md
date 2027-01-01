# Когда FlowKit проверяет состояние по контракту?

Когда часть **меняют** — через `set` или результатом операции. Новое содержимое должно быть верным целиком, иначе не записывается ничего. При чтении записи и документы по контракту не проверяются, поэтому запись, испорченная руками, видна до следующего изменения. Работы читаются строже.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p lab/contracts
echo "Измерь ток и запиши его." > lab/measure.md
cat > lab/extension.yaml <<'Y'
format: 2
id: lab
version: 1.0.0
description: Испытательный стенд
skills:
  measure: {description: Измерить ток привода, instructions: measure.md}
state:
  stand: {kind: document, schema: contracts/stand.yaml}
  tools: {kind: records, fields: contracts/tool.yaml}
Y
printf 'properties: {limits: {type: object, properties: {current: {type: number}}}}\n' > lab/contracts/stand.yaml
printf 'required: [title]\nproperties: {title: Название, place: Где лежит}\n' > lab/contracts/tool.yaml
flowkit connect ./lab robotics/lab
-->

## Что проверяется при изменении

| Часть | Что проверяет `set` | Что проверяется в ответе операции |
|---|---|---|
| `records` | Только изменяемую запись | Все записи части: старая неверная запись провалит весь ответ |
| `document` | Весь документ после изменения | Весь документ |
| `works` | Изменённую работу по [правилам работ](works.md) | Форму всех работ, а ещё имя каждой новой и изменённые `parent` и `after` ([какие связи допустимы](work-order.md), [пределы проверок](works.md#статусы)) |

Поля, добавленные в `fields` объявления работ, принимают любое значение.

Записи без обязательного поля не появится, а неверное значение ничего не изменит:

<!-- run: fails -->
```sh
flowkit set robotics.lab tools.клещи place="Верхний ящик"
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'tools.клещи: ''title'' is a required property'
  details:
    label: tools.клещи
    pointer: ''
    constraint: required
```

<!-- run: fails -->
```sh
flowkit set robotics.lab stand limits.current="много"
```

<!-- output -->
```
error:
  code: schema_validation
  message: 'stand/limits/current: ''много'' is not of type ''number'''
  details:
    label: stand
    pointer: /limits/current
    constraint: type
```

`pointer` называет место в содержимом, `constraint` — нарушенное правило.

## Вложенные значения

Вложенное значение в поле записи задают только целиком: `limits={current: 2.5}`. Путь `limits.current=2.5` работает только в документе. В записи это было бы имя поля с точкой, а его контракт обычно не знает.

## Что проверяется при чтении

**У `records` и `document` меньше.** Запись, отредактированная руками и нарушающая контракт, по-прежнему показывается и передаётся операциям. Отказ придёт при следующем изменении этой же записи. Поэтому расширение не должно считать всё в состоянии верным, если файлы правят руками. А новая версия с более строгим контрактом должна привести старые записи в порядок [переносом состояния](upgrading-extensions.md).

**У `works` строже**, потому что на их форме держатся правила работ: одна работа с незнакомым полем, неверным статусом или без заголовка делает [нечитаемой всю часть](state-damage.md).

## Последнее поле

**Очистка последнего поля записи удаляет запись**, даже если в контракте есть обязательные поля: не остаётся ничего, что могло бы быть неверным. Пустой документ остаётся пустым документом, а вложенный объект, из которого убрали последний ключ, остаётся как `{}`.
