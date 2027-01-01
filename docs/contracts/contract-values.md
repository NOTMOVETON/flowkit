# Как передать в постановке заметку или файл?

Особым объявлением в контракте. Поле с `format: reference` — это ссылка на заметку, и FlowKit проверяет, что такая заметка есть. Объект с единственным полем `file` или `path` — это файл, который FlowKit передаёт исполнителю [поручения](assignments.md). Обычная форма контрактов описана в [заметке о контрактах](contract-files.md).

## Заметки: format: reference

`{type: string, format: reference}` на поле или на элементах списка говорит, что значение — [ссылка на заметку](note-references.md). FlowKit проверяет его, когда передаётся постановка:

- нет такой заметки или такой редакции ещё нет — `unknown_note`;
- значение другой формы — `invalid_note_reference`.

Ссылка без адреса ведёт в экземпляр, который вызывает через `--from`, а без него — в экземпляр самого навыка. Проверяются только поля верхнего уровня и списки верхнего уровня, не значения глубже.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
mkdir -p extensions/research/contracts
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
cat > extensions/research/contracts/brief.yaml <<'Y'
required: [task]
properties:
  task: What must be found out
  based_on: {type: array, items: {type: string, format: reference}, description: Notes to start from}
Y
flowkit connect ./extensions/research robotics
-->
Здесь у навыка есть поле `based_on` — список ссылок, а заметки `dds` в экземпляре нет:

<!-- run: fails -->
```sh
flowkit open robotics.investigate --inputs '{task: Измерь задержку DDS, based_on: [dds]}'
```
<!-- output -->
```
error:
  code: unknown_note
  message: 'based_on: robotics has no note ''dds'' in its map.'
  details:
    field: based_on
    reference: dds
```

## Файлы: объект с одним полем file или path

Исполнитель в другой сессии может не иметь доступа к файлу заказчика. Поэтому вход, объявленный объектом с ровно одним полем `file` или `path`, передаёт сам файл. Объект должен быть закрытым, а поле обязательным:

```yaml
properties:
  report:
    type: object
    additionalProperties: false
    required: [file]
    properties: {file: {type: string}}
```

Значение — путь от корня проекта. Разница между двумя полями — в том, когда читается содержимое:

```mermaid
sequenceDiagram
  participant c as Заказчик
  participant f as FlowKit
  participant e as Исполнитель
  c->>f: assignments.create с путём к файлу
  Note over f: file - копирует содержимое сейчас
  Note over f: path - только проверяет, что файл читается
  c->>c: правит файл
  e->>f: assignments.attachment
  f-->>e: file - прежняя копия, path - файл как он есть теперь
```

Файл — это не больше 8 МиБ текста в UTF-8. Отсутствующий даёт `missing_file`, файл из `.git`, `.flowkit` или `.secrets` — `invalid_attachment`. Такой объект может стоять и глубже в постановке или в списке.

Всё это происходит только для поручений. Навык, открытый напрямую, получает путь как обычное значение, и никто его не проверяет.

## Другие форматы

Проверяются и форматы JSON Schema `date`, `time`, `email`, `idn-email`, `ipv4`, `ipv6`, `uuid` и `regex`: значение, которое их нарушает, даёт `schema_validation`. Любой другой формат, например `uri` или `date-time`, — только пометка для читателя: `uri` примет и `not a uri`.
