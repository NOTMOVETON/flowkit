# Как описываются вход и результат навыка?

Контрактом — небольшим YAML-файлом в расширении. В нём перечислены поля, которые могут войти или выйти, какие из них обязательны и кто их заполняет. Так же описываются операции и записи и документ [состояния](state-parts.md). FlowKit сверяет с контрактом каждое значение перед запуском навыка или операции и перед приёмом результата. Необъявленное поле отклоняется.

Форм две. **Короткая** занимает несколько строк и позволяет FlowKit [заполнять поля](contract-system-fields.md). **Полная** — это JSON Schema 2020-12 для всего, что короткой не выразить. Файл читается как полная форма, если на верхнем уровне есть `type` или `$schema`.

## Полный пример

Это постановка навыка `investigate`, названная в [манифесте](extension-yaml.md) как `inputs: contracts/brief.yaml`:

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
mkdir -p extensions/research/contracts robotics/arm/firmware
cat > extensions/research/extension.yaml <<'Y'
format: 2
id: research
version: 1.0.0
description: Answer questions with evidence
skills:
  investigate:
    description: Answer a bounded question with evidence and limits
    inputs: contracts/brief.yaml
    instructions: {text: "Look at the primary sources first."}
Y
-->
<!-- file: extensions/research/contracts/brief.yaml -->
```yaml
# Постановка исследования.
required: [task]
properties:
  task: What must be found out
  based_on: {type: array, items: {type: string, format: reference}, description: Notes to start from}
  depth: {type: string, enum: [quick, normal, deep], description: How deep to dig}
system:
  code: instance.project.code
  mode: call.mode
settings:
  depth: normal
```
<!-- setup
flowkit approve --path extensions/research
flowkit connect ./extensions/research robotics
printf 'format: 1\nextension: research\nproject: {code: arm/firmware}\nsettings: {depth: deep}\n' > robotics/instance.yaml
-->

Вызывающий передаёт задачу. FlowKit добавляет папку с кодом, режим и глубину, заданную в этом экземпляре:

<!-- run -->
```sh
flowkit open robotics.investigate --inputs '{task: Измерь задержку DDS}' | sed -n '/^## Brief/,/^## Inputs/p' | grep '^[A-Za-z]'
```
<!-- output -->
```
From the caller:
task: Измерь задержку DDS
Filled by FlowKit:
code: /home/you/wiki/robotics/arm/firmware
mode: human
Settings of the instance:
depth: deep
```

Необъявленное поле отклоняется ещё до выдачи навыка:

<!-- run: fails -->
```sh
flowkit open robotics.investigate --inputs '{task: Измерь задержку DDS, deadline: завтра}'
```
<!-- output -->
```
error:
  code: schema_validation
  message: 'robotics.investigate inputs: Additional properties are not allowed (''deadline'' was unexpected)'
  details:
    label: robotics.investigate inputs
    pointer: ''
    constraint: additionalProperties
```

## Короткая форма

| Поле | Значение | Смысл |
|---|---|---|
| `required` | список полей | поля, которые должны быть |
| `properties.<field>` | текст или JSON Schema | что лежит в поле |
| `system.<field>` | [источник](contract-system-fields.md) | поле заполняет FlowKit |
| `settings.<field>` | значение | значение по умолчанию у [настройки](contract-system-fields.md) |

Все четыре необязательны, другой ключ на верхнем уровне — `invalid_contract`. Имена из `settings` должны быть в `properties`, имена из `required` — в `properties` или `system`.

**Текст** в значении поля — это его описание. Такое поле принимает любое непустое значение: непустой текст, число, `true` или `false`, список или отображение, в которых что-то есть. `null` не принимается. Для большинства полей этого хватает: постановку читает агент, а не разборщик. **JSON Schema** сужает значение: `{type: string, enum: [quick, deep]}`. Дайте ей `description`: кроме имени, вызывающий видит о поле только эту строку.

`properties: {}` объявляет, что передать нельзя ничего. Пустой файл контрактом не является (`invalid_yaml`).

Вся короткая форма превращается в одну схему с `type: object` и `additionalProperties: false`, поэтому незнакомые поля на верхнем уровне всегда отклоняются. Внутри поля со своей схемой они отклоняются, только если так велит эта схема.

## Полная форма

Файл с `type` или `$schema` на верхнем уровне читается как JSON Schema 2020-12 дословно:

```yaml
type: object
additionalProperties: false
required: [samples]
properties:
  samples:
    type: array
    items: {$ref: "#/$defs/sample"}
$defs:
  sample:
    type: object
    required: [value, unit]
    properties: {value: {type: number}, unit: {enum: [ms, us]}}
```

У контракта навыка или операции на верхнем уровне обязательны `type: object` и `additionalProperties: false` (`invalid_contract`). Контракт записи или документа может быть открытым: тогда необъявленные поля принимаются. `system` и `settings` здесь невозможны. `$ref` может вести только внутрь того же файла, а `$schema`, если указана, — только на версию 2020-12 (`invalid_schema`). Из сети ради проверки FlowKit ничего не загружает.

Пока хватает короткой формы, пользуйтесь ею: любое её поле уже может быть схемой любой глубины. Полная нужна для правил между полями, вроде «или `link`, или `path`», и для `$defs`.

## Контракты Core

Навык может обойтись без `inputs` и `outputs`, операция обязана их назвать. Два контракта Core — значения по умолчанию для навыка, и называть их могут оба:

| Имя | Обязательные | Необязательные | Заполняет FlowKit |
|---|---|---|---|
| `core.brief` | `task` | `context`, `scope`, `criteria` | `mode` |
| `core.result` | `result` | | |

Другое `core.<name>` отклоняется с `invalid_contract`. `core.yaml` и `core.yml` — это файлы расширения. Core называет эти два контракта в своём манифесте полем `contracts`; у других расширений его нет, поэтому делиться контрактами друг с другом они не могут.

## Что всегда можно вернуть

У результата *навыка* всегда могут быть ещё три поля, объявлять их не нужно:

| Поле | Значение |
|---|---|
| `brief` | отображение: постановка, которой на деле пользовались |
| `assumptions` | список текстов: что предположено, потому что спросить было некого |
| `open_questions` | список текстов |

Если контракт сам объявляет такое имя, действует его схема. Результат *операции* этих полей не получает и не может содержать `ok`, `replayed` и `saved`: это части ответа `call` (`invalid_proposal`).

## Когда что проверяется

```mermaid
sequenceDiagram
  participant c as Заказчик
  participant f as FlowKit
  participant e as Исполнитель
  c->>f: assignments.create с постановкой
  f->>f: сверяет постановку с контрактом входа
  f-->>c: отказ, если постановка не подходит
  e->>f: берёт поручение
  f-->>e: навык, постановка и контракты
  e->>f: assignments.complete с результатом
  f->>f: сверяет результат с контрактом результата
```

На схеме путь через [поручение](assignments.md): проверяются оба конца. Остальные случаи:

| Момент | Что проверяется |
|---|---|
| расширение загружается, в том числе `flowkit validate` | сам контракт: форма, схема, значения по умолчанию |
| читается `instance.yaml` | значения в `settings` |
| навык открыт с `--inputs`, вызвана операция, создано поручение | все значения постановки |
| навык открыт без `--inputs` | ничего не отклоняется; в ответе видно, каких обязательных полей не хватает |
| поручение завершено, операция ответила | результат |
| изменена запись или документ | то, что изменили |

Сессия, которая сама открыла навык и сама по нему работает, никому результат не возвращает, поэтому ни одна программа его не проверяет. Тогда контракт — это описание для агента.

Чего FlowKit не видит — правдиво ли и разумно ли значение. Текстовое поле примет любой текст. Напишите в описании, как выглядит хорошее значение, а в инструкции — что делать с плохим.

Ошибка в контракте делает неверным всё расширение. Ошибка называет файл:

<!-- run: fails -->
```sh
sed -i 's/required: \[task\]/required: [task, budget]/' extensions/research/contracts/brief.yaml
flowkit validate extensions/research
```
<!-- output -->
```
error:
  code: invalid_contract
  message: 'contracts/brief.yaml: Declare these fields in properties: budget.'
  details:
    fields:
    - budget
    extension: research@1.0.0
    path: contracts/brief.yaml
```

Особые значения — ссылки на заметки и файлы — описаны в [заметке о том, как передать их в постановке](contract-values.md).
