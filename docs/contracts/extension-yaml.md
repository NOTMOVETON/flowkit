# Что может стоять в extension.yaml?

`extension.yaml` — это манифест расширения: один файл, в котором сказано, из чего состоит метод. В нём названы навыки и их тексты, операции, программы, нужные секреты, типы заметок и связи, начальные папки и части состояния. Чего в манифесте нет, того для FlowKit не существует, даже если файл лежит в папке. Обязательны `format: 2`, `id`, `version`, `description` и хотя бы один навык.

FlowKit проверяет манифест целиком, вместе со всеми названными в нём файлами, при каждой загрузке расширения. Поэтому расширение либо верно во всех частях, либо не работает вовсе. Ту же проверку без установки делает [`flowkit validate <folder>`](../reference/commands/extensions.md#validate); что она находит, описано в [заметке о проверке расширения](extension-validation.md). Как собрать расширение по шагам, показывает сценарий [«Как написать самое маленькое расширение»](../scenarios/write-smallest-extension.md).

## Что на что ссылается

Стрелка на схеме значит «называет». Всё названное внутри расширения должно существовать.

```mermaid
flowchart LR
  entry["entry: вводный текст"] --> text["Тексты и именованные части"]
  skill["Навык"] --> text
  skill --> contract["Контракты"]
  skill -->|use| other["Другой навык"]
  skill --> op
  subgraph run["Код: операции и программы"]
    op["Операция"]
    prog["Программа"]
  end
  op --> contract
  run --> code["Файлы кода"]
  run --> secret["Секрет"]
  type["Тип заметки"] -->|on_change| op
  rel["Связь"] -->|from, to| type
  part["Часть состояния"] --> contract
```

Кроме того, `migrate` называет операцию, а `initialize` — навык. Разделы манифеста описаны в отдельных заметках:

| Раздел | Заметка |
|---|---|
| `feedback` | [адрес для замечаний](extension-feedback-address.md) |
| `entry`, `assemblies` и тексты навыков | [как записываются тексты](extension-texts.md) |
| `skills`, `operations`, `programs`, `secrets` | [навыки, операции, программы и секреты](extension-skills-and-code.md) |
| `types`, `relations`, `layout`, `state`, `migrate` | [типы, связи, папки и состояние](extension-types-and-state.md) |
| `inputs`, `outputs` | [файлы контрактов](contract-files.md) |

## Полный пример

Здесь есть все поля, какие могут стоять на верхнем уровне. Названные файлы лежат в той же папке.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
E=extensions/research; mkdir -p $E/instructions $E/contracts $E/operations $E/templates $E/programs
for i in order method record; do echo "Text of $i." > $E/instructions/$i.md; done
echo "# Title" > $E/templates/report.md
printf 'required: [task]\nproperties:\n  task: What must be found out\n' > $E/contracts/brief.yaml
printf 'required: [found]\nproperties:\n  found: What was found\n' > $E/contracts/report.yaml
printf 'required: [title]\nproperties:\n  title: What was measured\n  value: The value\n' > $E/contracts/sample.yaml
printf 'properties:\n  last: The last step that was finished\n' > $E/contracts/progress.yaml
printf 'properties:\n  from: Old version\n  to: New version\n' > $E/contracts/versions.yaml
printf 'import json, sys\njson.dump({"result": {"found": "nothing"}}, sys.stdout)\n' > $E/operations/count.py
cp $E/operations/count.py $E/operations/migrate.py
echo 'print("samples")' > $E/programs/chart.py
-->
<!-- file: extensions/research/extension.yaml -->
```yaml
format: 2
id: research
version: 1.0.0
description: Answer questions with evidence
feedback: https://example.org/research/issues
requires: {core: ">=1.0,<2"}
entry: order                              # отдаётся при входе в экземпляр

assemblies:                               # именованные части
  order: {file: instructions/order.md}
  method: {file: instructions/method.md}
  delivery: {text: "Give the answer first, then the evidence."}
  record: {file: instructions/record.md}

skills:
  frame:
    description: Turn a short request into a full brief
    outputs: contracts/brief.yaml
    instructions: [core.brief_form, core.frame]
  investigate:
    description: Answer a bounded question with evidence and limits
    inputs: contracts/brief.yaml
    outputs: contracts/report.yaml
    instructions: [core.framing, method, delivery, record]
    use:
      prepare: {target: frame, instructions: {text: "Name the units."}, required_inputs: [task]}
    operations: [count]
    delegation: {context: [core.flowkit, core.behaviour, order]}

operations:
  count:
    description: Count the samples
    inputs: core.brief
    outputs: contracts/report.yaml
    handler: operations/count.py
    timeout: 20
    secrets: [archive-key]
  migrate:
    description: Bring old state into the form of this version
    inputs: contracts/versions.yaml
    outputs: contracts/report.yaml
    handler: operations/migrate.py

programs:
  chart:
    description: A page with the samples
    run: [python3, programs/chart.py]
    secrets: [archive-key]
    url: http://127.0.0.1:8400/

secrets:
  archive-key: {description: Key of the archive of samples, as: value, required: false}

types:
  report:
    description: The finished answer to one question
    when: At the end of an investigation
    template: templates/report.md
    on_change: {hint: "Notes based on this report may need a review."}

relations:
  supports: {description: "The source gives evidence for the target.", from: [report], to: [report, core.note]}

layout:
  reports: Finished reports

state:
  works: {include: core.works, fields: {estimate: Hours of work}}
  samples: {kind: records, fields: contracts/sample.yaml}
  progress: {kind: document, schema: contracts/progress.yaml, file: progress.yaml}

migrate: migrate
initialize: frame
```
<!-- run -->
```sh
flowkit validate extensions/research
```
<!-- output -->
```
valid: true
extension: research@1.0.0
description: Answer questions with evidence
skills:
- frame
- investigate
operations:
- count
- migrate
programs:
- chart
secrets:
- archive-key
types:
- report
relations:
- supports
state:
- works
- samples
- progress
```

## Поля верхнего уровня

| Поле | Значение | По умолчанию | Смысл |
|---|---|---|---|
| `format` | число `2`, обязательно | | версия формата |
| `id` | имя, обязательно | | имя расширения. `core` занято расширением Core: расширение с таким `id` нельзя ни установить, ни подключить (`reserved_id`) |
| `version` | `X.Y.Z`, обязательно | | три числа без ведущих нулей, текстом. `1.0` не принимается |
| `description` | текст, обязательно | | для чего метод. По нему люди выбирают расширение; его же показывает экземпляр без своего описания |
| `requires.core` | сравнения через запятую | любая | с какими версиями Core расширение работает |
| `entry` | секция | ничего | вводный текст для каждой сессии, входящей в экземпляр |
| `assemblies` | объект: имя → секция | пусто | именованные части инструкций |
| `skills` | объект, минимум один | | что агент может сделать этим методом |
| `operations` | объект | пусто | код, который вызывает навык или агент |
| `programs` | объект | пусто | код, который запускает человек |
| `secrets` | объект | пусто | ключи, нужные операциям и программам |
| `types`, `relations` | объект | пусто | виды заметок и ссылок |
| `layout` | объект: папка → текст | пусто | начальные папки экземпляра |
| `state` | объект | пусто | что метод помнит помимо заметок |
| `migrate` | имя операции | нет | переводит состояние при [обновлении](upgrading-extensions.md) |
| `initialize` | имя навыка | навык `initialize`, если он есть, иначе навык Core | предлагается после `connect` |

Все имена в манифесте начинаются с маленькой латинской буквы и дальше состоят из маленьких латинских букв, цифр, `_` и `-`. Пути считаются от папки расширения и из неё не выходят. Файл нельзя использовать, если часть его пути начинается с точки или называется `__pycache__` или `node_modules`: такие не устанавливаются. Поле `process` принимается и не учитывается, любое другое незнакомое поле — отказ.

`requires.core` сравнивает знаками `>=`, `<=`, `==`, `>` и `<`, за каждым — от одного до трёх чисел: `">=1.0,<2"`. Недостающие числа считаются нулями. Если версия Core вне диапазона, расширение не загружается (`core_incompatible`). Потребовать можно только `core`: для других расширений такого поля нет. Расширение, которое вызывает чужой навык, называет его в `use`, а есть ли оно в проекте, решает проект.
