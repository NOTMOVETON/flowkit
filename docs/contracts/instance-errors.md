# Что FlowKit не принимает в instance.yaml и как это починить?

Ошибка, из-за которой `instance.yaml` не загружается, отключает только свой экземпляр. Команды для него отвечают `broken_instance`, остальной проект работает. `flowkit rules <address> --check` читает файл целиком и показывает все найденные ошибки, в том числе [ошибки правил работающего экземпляра](local-rules-check.md#проверить). При отказе в загрузке остальные команды называют первую причину. Исправьте файл и запустите проверку снова. Каждая команда читает файл заново.

Что при этом продолжает работать в проекте, описано в заметке [о сломанном экземпляре](broken-instances.md). Причины вне этого файла, например пропавшая папка или незаконченное слияние, перечислены в [причинах поломки](broken-instance-reasons.md). Сами поля — в [обзоре instance.yaml](instance-yaml.md).

## Что отклоняется

| Ошибка | Код |
|---|---|
| `format` отсутствует или не равен числу 1; навык, часть состояния или потребность в секрете, которых нет у расширения; занятое имя типа; другое значение `extensions`; `on_change` с операцией, которой нет; место, нарушающее [правила мест](instance-paths.md) | `invalid_instance` |
| Неизвестное поле; нет `extension`; нет `description` у типа | `invalid_fields` |
| Пустой текст; список или текст там, где нужно объект; часть состояния не `true` и не `false`; неверное правило на изменение | `invalid_value` |
| Ключ или идентификатор расширения, который не годится в имя расширения, например `Bad` | `invalid_name` |
| Настройка, не объявленная ни в одном контракте | `unknown_setting` |
| Значение, не подходящее по контракту настройки | `schema_validation` |
| Замена текста, который навык не использует, или замена с `state_fields` или новыми именами | `invalid_replacement` |
| Замена простым текстом без `text:` или именованной частью, которой нет | `invalid_assembly`, `unknown_assembly` |
| `use` с целью другого вида или занятый псевдоним; неверная цель на `ext:` | `invalid_use`; `invalid_address` |
| Названный файл не существует (`rules`, `add`, `replace`, `template`) | `missing_file` |
| Файл или место вне проекта без разрешения; в сообщении есть команда, которая разрешает | `path_not_approved` |
| Файл в `.git` или `.flowkit`; файл или место в `.secrets` или в собственных папках FlowKit пользователя; имя секрета, выходящее за хранилище | [`invalid_path`](paths.md#пути-которые-не-открывает-никакое-разрешение) |
| Расширение, не объявленное в `flowkit.yaml` | `extension_not_declared` |

Отсутствующие папки в `project` в этом списке не значатся: они экземпляр [не ломают](instance-paths.md).

## Как выглядит проверка

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
E=extensions/research; mkdir -p $E/contracts $E/operations
printf 'required: [task]\nproperties:\n  task: What must be found out\n  depth: {type: string, enum: [quick, normal, deep], description: How deep to dig}\nsettings: {depth: normal}\n' > $E/contracts/brief.yaml
printf 'properties:\n  title: What was measured\n' > $E/contracts/sample.yaml
printf 'import json, sys\njson.dump({"result": {"result": "nothing"}}, sys.stdout)\n' > $E/operations/count.py
cat > $E/extension.yaml <<'Y'
format: 2
id: research
version: 1.0.0
description: Answer questions with evidence
assemblies:
  method: {text: "Look at the primary sources first."}
  delivery: {text: "Give the answer first, then the evidence."}
skills:
  frame:
    description: Turn a short request into a full brief
    instructions: [core.frame]
  investigate:
    description: Answer a bounded question with evidence and limits
    inputs: contracts/brief.yaml
    instructions: [method, delivery]
    operations: [count]
operations:
  count: {description: Count the samples, inputs: core.brief, outputs: core.result, handler: operations/count.py, secrets: [archive-key]}
secrets:
  archive-key: {description: Key of the archive of samples, required: false}
state:
  works: core.works
  samples: {kind: records, fields: contracts/sample.yaml}
Y
flowkit approve --path $E
flowkit connect core robotics
flowkit connect ./$E robotics/arm --name manipulator
-->
<!-- file: robotics/arm/instance.yaml -->
```yaml
format: 1
extension: research
settings: {depth: deepest, colour: red}
skills:
  investigate:
    replace: {intro: {text: Коротко.}}
  report: false
```
<!-- run -->
```sh
flowkit rules robotics.manipulator --check
```
<!-- output -->
```
instance: robotics.manipulator
file: /home/you/wiki/robotics/arm/instance.yaml
valid: false
problems:
- code: invalid_instance
  message: research has no skill report.
  details:
    names:
    - report
    known:
    - frame
    - investigate
- code: schema_validation
  message: 'setting depth: ''deepest'' is not one of [''quick'', ''normal'', ''deep'']'
  details:
    label: setting depth
    pointer: ''
    constraint: enum
- code: unknown_setting
  message: No skill of research has the setting 'colour'.
  details:
    setting: colour
    known:
    - depth
- code: invalid_replacement
  message: Skill investigate does not use an assembly 'intro'.
  details:
    field: skills investigate replace
    assembly: intro
    used:
    - delivery
    - method
```
<!-- run: fails -->
```sh
flowkit open robotics.manipulator
```
<!-- output -->
```
error:
  code: broken_instance
  message: 'robotics.manipulator is disabled: research has no skill report.'
  details:
    address: robotics.manipulator
    reason:
      code: invalid_instance
      message: research has no skill report.
      details:
        names:
        - report
        known:
        - frame
        - investigate
```

Чтобы починить файл, исправьте перечисленные строки и запустите проверку ещё раз. Заметки и состояние отключённого экземпляра никто не трогает.

Проверка говорит, что файл подходит расширению. Она не говорит, что секрет сохранён и разрешён и что тексты — хорошие инструкции. Как результат увидит агент, показывает `flowkit open <address>.<skill>`.
