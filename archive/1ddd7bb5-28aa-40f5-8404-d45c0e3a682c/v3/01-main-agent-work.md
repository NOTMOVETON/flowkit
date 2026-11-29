---
type: core.note@0.1.5
id: 1ddd7bb5-28aa-40f5-8404-d45c0e3a682c
relations: []
version: 3
---

# Сценарий 1. Основной агент выполняет работу в mock-alpha

Статус: предложение для последовательного ревью. Команды, имена полей и синтаксис сборки ниже — целевая модель, а не возможности действующего CLI. Файлы фикстуры пока не созданы. Здесь показан существенный срез будущего пакета mock-alpha; mock-beta и подагент относятся к следующим сценариям.

## Запрос и исходная ситуация

Человек: «В экземпляре alpha (mock-alpha) выполни следующий пункт плана: запиши метку ALPHA в /tmp/flowkit-alpha-marker.md, прочитай файл и проверь точное совпадение. Сохрани результат работы. Затем создай диагностический отчёт этой сессии».

Агент выбирает `s-main` ключом сессии этого прогона и входит в уже существующий экземпляр `alpha`, установленный из `mock-alpha@0.1.0`. Истории чтения у агента нет. Состояние проекта уже есть: пункт `mark` ожидает выполнения. Агент выполняет всю работу сам средствами своей среды; FlowKit выдаёт инструкции и фиксирует сообщённый результат, но не создаёт агентов и не наблюдает shell.

До первой команды среда загрузила `fixture/AGENTS.md`. Его точный текст для этого сценария:

```text
FlowKit выдаёт инструкции и сохраняет состояние работы. Вход: flowkit context INSTANCE --session SESSION. Подробности операции: flowkit operation NAME. Перед изменением используй revision из последнего ответа; при конфликте перечитай состояние и согласуй изменение. Пакеты устанавливай и настраивай по инструкциям flowkit operation package.install и instance.configure; после правки проверяй через instance.validate. Предметные действия выполняй средствами своей среды. Получить инструкции ещё раз можно явным повторным запросом. Диагностический Markdown создавай явной командой; автоматически его не обновляй.
```

Сборка `entry` явно не включает этот bootstrap; отсутствие повтора не зависит от истории чтения. Полную фундаментальную инструкцию всегда можно запросить командой `flowkit instructions pkg:foundation@0.1.0 tool`. Полный текст `foundation/tool.md` совпадает с приведённым bootstrap из `fixture/AGENTS.md`: источники разные, содержимое одинаковое. В реальной проверке текст загрузки и источник фиксируются отдельно от команд FlowKit.

## Предлагаемая фикстура

Ключ в `processes` — авторский ID процесса, значение — путь к его описанию. `roadmap.current=mark` — пункт плана, а `work.process=create-marker` — процесс его выполнения. Теперь пакет содержит четыре доступных навыка и два процесса; ниже показан один полный прогон `create-marker` через `marker`. Доступные навыки не задают автоматически выполняемую последовательность; `revise-marker` в этой работе не запускается. Для инструкций, шаблонов и текстовых результатов используется `.md`, для системных описаний и структурированных данных — `.yaml`.

Все пути ниже буквальные, без ссылок на ещё несуществующие файлы. `pkg:foundation@0.1.0/` адресует точную установленную версию пакета; `instance:/` — экземпляр, выбранный командой, без его имени в переиспользуемом пакете. Относительные ссылки разрешаются относительно содержащего YAML. Физическое расположение произвольно.

```text
fixture/
├── AGENTS.md
├── packages/
│   ├── foundation/
│   │   ├── extension.yaml
│   │   ├── tool.md
│   │   └── ontology.md
│   └── mock-alpha/
│       ├── extension.yaml
│       ├── parts.yaml
│       ├── helpers.yaml
│       ├── process.yaml
│       ├── revise-process.yaml
│       ├── assignment.md
│       ├── navigation.md
│       ├── plan.md
│       ├── marker/SKILL.md
│       ├── prepare/SKILL.md
│       ├── inspect/SKILL.md
│       ├── summarize/SKILL.md
│       └── state.md
└── alpha/
    ├── instance.yaml
    ├── project.md
    ├── style.md
    └── state.yaml
```

Существенное содержимое системных YAML; `text`, `file`, `include` и `render` — один универсальный механизм упорядоченной сборки. Названия `entry`, `execute`, `local` авторские. Системных типов «стиль» или «вход» здесь нет.

<details>
<summary>Системные описания пакетов и экземпляра</summary>

```yaml
# packages/foundation/extension.yaml
id: foundation
version: 0.1.0
instructions:
  tool:
    - file: tool.md
# packages/mock-alpha/extension.yaml
id: mock-alpha
version: 0.1.0
dependencies: [foundation@0.1.0]
processes: {create-marker: process.yaml, revise-marker: revise-process.yaml}
skills:
  marker:
    caller: {include: parts.yaml#/card}
    executor: {include: extension.yaml#/instructions/execute}
  prepare:
    caller: {include: helpers.yaml#/prepare/caller}
    executor: {include: helpers.yaml#/prepare/executor}
  inspect:
    caller: {include: helpers.yaml#/inspect/caller}
    executor: {include: helpers.yaml#/inspect/executor}
  summarize:
    caller: {include: helpers.yaml#/summarize/caller}
    executor: {include: helpers.yaml#/summarize/executor}
instructions:
  ontology:
    - file: pkg:foundation@0.1.0/ontology.md
  local:
    - include: parts.yaml#/local
  entry:
    - include: extension.yaml#/instructions/ontology
    - text: 'Расширение: mock-alpha проверяет доставку инструкций на записи метки.'
    - include: instance:/instance.yaml#/instructions/identity
    - include: extension.yaml#/instructions/local
    - render: {data: 'instance:/state.yaml', template: state.md}
  execute:
    - text: 'Выполни назначенную работу по следующей инструкции.'
    - include: parts.yaml#/contract_input
    - include: parts.yaml#/contract_output
    - file: marker/SKILL.md
# packages/mock-alpha/helpers.yaml
prepare:
  input:
  - text: 'Вход: path — абсолютный путь временного файла; marker — назначенная метка.'
  output:
  - text: 'Выход: prepared — подготовленные входные данные {path, marker}.'
  caller:
  - include: '#/prepare/input'
  - include: '#/prepare/output'
  executor:
  - include: '#/prepare/input'
  - include: '#/prepare/output'
  - file: prepare/SKILL.md
inspect:
  input:
  - text: 'Вход: path — абсолютный путь временного файла; expected — ожидаемый текст.'
  output:
  - text: 'Выход: actual — прочитанный текст; matches — точное совпадение, boolean.'
  caller:
  - include: '#/inspect/input'
  - include: '#/inspect/output'
  executor:
  - include: '#/inspect/input'
  - include: '#/inspect/output'
  - file: inspect/SKILL.md
summarize:
  input:
  - text: 'Вход: result — сохранённый результат работы.'
  output:
  - text: 'Выход: summary — краткое резюме результата.'
  caller:
  - include: '#/summarize/input'
  - include: '#/summarize/output'
  executor:
  - include: '#/summarize/input'
  - include: '#/summarize/output'
  - file: summarize/SKILL.md
# packages/mock-alpha/parts.yaml
contract_input:
  - text: 'Вход: path — абсолютный путь временного файла; marker — точный текст.'
contract_output:
  - text: 'Выход: path — проверенный путь; actual — прочитанный текст; verified — точное совпадение, boolean.'
card:
  - text: 'Навык marker.'
  - include: '#/contract_input'
  - include: '#/contract_output'
  - render:
      data: {work: 'instance:/state.yaml#/work', revision: 'instance:/state.yaml#/revision', instance: '$instance.id', session: '$session.id'}
      template: assignment.md
local:
  - text: 'Навык marker: записать и проверить метку; вход {path, marker}; выход {path, actual, verified}. Доступны prepare — подготовить вход, inspect — проверить файл, summarize — кратко описать результат; процессы create-marker — создать метку и revise-marker — изменить метку.'
  - include: process.yaml#/instructions
  - render: {data: 'instance:/state.yaml', template: plan.md}
  - render: {data: {instance: '$instance.id', session: '$session.id'}, template: navigation.md}
# packages/mock-alpha/process.yaml
id: create-marker
skills: [marker, prepare, inspect, summarize]
instructions:
  - text: 'Процесс create-marker: ready → executing → done. В ready разрешён work.begin, в executing — work.finish после проверки; в done переходов нет.'
transitions:
  begin:
    from: ready
    to: executing
    operation: work.begin
    effects: {work.status: executing, revision: increment}
  finish:
    from: executing
    to: done
    operation: work.finish
    requires: 'result.verified == true'
    effects:
      work.status: done
      work.step: checked
      work.result: argument.result
      roadmap.current: state.roadmap.next
      roadmap.next: null
      revision: increment
# packages/mock-alpha/revise-process.yaml
id: revise-marker
skills: [marker, prepare, inspect, summarize]
instructions:
  - text: 'Процесс revise-marker (изменение метки): ready → executing → done. В ready разрешён work.begin, в executing — work.finish после проверки; в done переходов нет.'
transitions:
  begin:
    from: ready
    to: executing
    operation: work.begin
    effects: {work.status: executing, revision: increment}
  finish:
    from: executing
    to: done
    operation: work.finish
    requires: 'result.verified == true'
    effects:
      work.status: done
      work.step: checked
      work.result: argument.result
      roadmap.current: state.roadmap.next
      roadmap.next: null
      revision: increment
# alpha/instance.yaml
id: alpha
extension: mock-alpha@0.1.0
instructions:
  identity:
    - file: project.md
    - file: style.md
```

</details>

Точные короткие тексты остальных источников:

| Источник | Полный текст |
|---|---|
| `foundation/tool.md` | Полный текст bootstrap из `fixture/AGENTS.md`, приведённый выше. |
| `foundation/ontology.md` | `Основа: note хранит результат; based_on связывает новую версию с прочитанной предыдущей. Указывай точные версии.` |
| `alpha/project.md` | `Проект alpha: нейтральная проверка FlowKit. Работай только с назначенным временным файлом.` |
| `alpha/style.md` | `Стиль alpha: короткий русский ответ; результат, затем проверка.` |
| `marker/SKILL.md` | `Запиши назначенный текст в назначенный файл без перевода строки, прочитай файл и сравни точное содержимое. При несовпадении не объявляй успех.` |
| `prepare/SKILL.md` | `Проверь абсолютный путь и назначенную метку, подготовь их для записи. Не изменяй файл.` |
| `inspect/SKILL.md` | `Прочитай назначенный файл и сравни его точное содержимое с ожидаемым текстом.` |
| `summarize/SKILL.md` | `Кратко опиши сохранённый результат работы и выполненную проверку.` |
| `assignment.md` | `Назначение {{work.id}}: path={{work.input.path}}, marker={{work.input.marker}}. Исполнение: flowkit instructions {{instance}} execute --session {{session}}. Начало: flowkit work begin {{instance}} {{work.id}} --revision {{revision}} --session {{session}}.` |
| `navigation.md` | `Навигация: flowkit context {{instance}} --part local; flowkit context {{instance}} --part ontology; flowkit skill describe {{instance}} marker; flowkit operation work.begin; flowkit operation work.finish. Полная сборка входа: flowkit context {{instance}} --session {{session}}.` |
| `plan.md` | `План: {{roadmap.current}} — записать {{work.input.marker}}; следующий пункт {{roadmap.next}}.` |
| `state.md` | `Состояние: {{work.id}}, {{work.status}}; шаг {{work.step}}; план {{roadmap.current}}; результат {{work.result или «отсутствует»}}.` |

`render.data` разрешает указанные ссылки в данные; `$instance.id` и `$session.id` обозначают выбранные аргументами экземпляр и сессию. Поэтому в `assignment.md` нет имени `alpha`: оно появляется только в результате рендера. `--part ontology` и `--part local` адресуют одноимённые объявленные части `instructions`. Вызов карточки разрешён при `ready` и получает полный снимок S0 для рендера. `process.yaml` задаёт состояния и эффекты именно пакета: названия `ready/executing/done` не являются встроенным процессом FlowKit. Строка плана рендерится из текущего `state.yaml` по шаблону `plan.md`.

`project.md` и стиль статичны и не содержат текущей работы. Стиль обязателен, поскольку явно включён в `identity`; агент не решает, читать ли его. `execute` явно повторно включает общие авторские части `contract_input` и `contract_output` и добавляет тело навыка; фундаментальные и проектные части в неё не включены: ранее полученные инструкции остаются действующими. Это явный выбор сборки, а не скрытый кеш или дедупликация. Повторный запрос `entry` всегда вернёт её целиком.

## Полное состояние

`S0` — всё исходное `alpha/state.yaml`:

```yaml
revision: 1
work:
  id: mark-1
  process: create-marker
  status: ready
  step: write
  input: {path: /tmp/flowkit-alpha-marker.md, marker: ALPHA}
  result: null
roadmap: {current: mark, next: stop}
```

`S1` — всё состояние после начала:

```yaml
revision: 2
work:
  id: mark-1
  process: create-marker
  status: executing
  step: write
  input: {path: /tmp/flowkit-alpha-marker.md, marker: ALPHA}
  result: null
roadmap: {current: mark, next: stop}
```

`S2` — всё итоговое состояние:

```yaml
revision: 3
work:
  id: mark-1
  process: create-marker
  status: done
  step: checked
  input: {path: /tmp/flowkit-alpha-marker.md, marker: ALPHA}
  result: {path: /tmp/flowkit-alpha-marker.md, actual: ALPHA, verified: true}
roadmap: {current: stop, next: null}
```

## Основная сессия: команды и полные ожидаемые ответы

```text
Агент s-main
	1. flowkit context alpha --session s-main
	2. flowkit skill describe alpha marker --session s-main
	3. flowkit instructions alpha execute --session s-main
	4. flowkit work begin alpha mark-1 --revision 1 --session s-main
	   Агент записывает и читает файл средствами среды; это не команда FlowKit.
	5. flowkit work finish alpha mark-1 --revision 2 --result '{path: /tmp/flowkit-alpha-marker.md, actual: ALPHA, verified: true}' --session s-main
	6. flowkit diagnostic report s-main --output /tmp/flowkit-alpha-session.md
```

У команд 1–4 нет текстовых входов или входных файлов помимо аргументов выше; фактическое задание взято из `S0.work.input`. Вход команды 5 — точный `result` из её вызова. Ниже заданы все ответы; ссылки на блоки означают подстановку полного текста, а не сокращённый ответ инструмента.

1. Полный текст ответа первой команды; строки разделены переводом строки, соответствуют порядку сборки `entry`:

```text
Основа: note хранит результат; based_on связывает новую версию с прочитанной предыдущей. Указывай точные версии.
Расширение: mock-alpha проверяет доставку инструкций на записи метки.
Проект alpha: нейтральная проверка FlowKit. Работай только с назначенным временным файлом.
Стиль alpha: короткий русский ответ; результат, затем проверка.
Навык marker: записать и проверить метку; вход {path, marker}; выход {path, actual, verified}. Доступны prepare — подготовить вход, inspect — проверить файл, summarize — кратко описать результат; процессы create-marker — создать метку и revise-marker — изменить метку.
Процесс create-marker: ready → executing → done. В ready разрешён work.begin, в executing — work.finish после проверки; в done переходов нет.
План: mark — записать ALPHA; следующий пункт stop.
Навигация: flowkit context alpha --part local; flowkit context alpha --part ontology; flowkit skill describe alpha marker; flowkit operation work.begin; flowkit operation work.finish. Полная сборка входа: flowkit context alpha --session s-main.
Состояние: mark-1, ready; шаг write; план mark; результат отсутствует.
```

2. Четыре строки, полученные сборкой `card` (исполнительское тело `SKILL.md` не включено):

```text
Навык marker.
Вход: path — абсолютный путь временного файла; marker — точный текст.
Выход: path — проверенный путь; actual — прочитанный текст; verified — точное совпадение, boolean.
Назначение mark-1: path=/tmp/flowkit-alpha-marker.md, marker=ALPHA. Исполнение: flowkit instructions alpha execute --session s-main. Начало: flowkit work begin alpha mark-1 --revision 1 --session s-main.
```

3. Четыре строки: точный `text` из `execute`, полный текст `contract_input`, полный текст `contract_output`, затем весь `marker/SKILL.md` из таблицы. Все четыре строки приведены дословно в источниках выше. Контракт задаёт обвязка, а тело навыка описывает предметное действие. После чтения агент знает исполнительскую инструкцию и вход, но работа ещё не начата.
4. `Работа mark-1 начата. revision=2. Вход: path=/tmp/flowkit-alpha-marker.md, marker=ALPHA. После проверки: flowkit work finish alpha mark-1 --revision 2 --result RESULT --session s-main.`
5. `Работа mark-1 завершена. revision=3. Результат: path=/tmp/flowkit-alpha-marker.md, actual=ALPHA, verified=true. План: stop.`
6. `Отчёт сохранён: /tmp/flowkit-alpha-session.md.`

Итоговый ответ агента человеку: `Метка ALPHA записана в /tmp/flowkit-alpha-marker.md. Проверка: точное совпадение. Работа mark-1 завершена. Отчёт: /tmp/flowkit-alpha-session.md.`

## Диагностический отчёт и проверка

Markdown создаётся только командой 6, во временном файле. Он покрывает команды 1–5 до генерации, без рекурсивного включения своего Markdown. Полные требования источников заданы в [рабочем задании](../../../work/proposals/instruction-model/task.md), раздел «Отчёт по явному запросу и исторические данные».

Ожидается дерево одной сессии и пяти команд с буквальными TAB-отступами, все входы/выходы выше, дерево `entry → identity/local/process/render`, `card → contract_input/contract_output/assignment` и `execute → contract_input/contract_output/SKILL.md`. У каждой команды размещён полный снимок ПОСЛЕ неё: 1–3 — S0, 4 — S1, 5 — S2; в настоящем отчёте содержимое YAML подставляется целиком, без ссылок S0/S1/S2, без «до» и diff. Для каждого источника приводятся сохранённый фактический текст, прямая кликабельная ссылка на реально существующий источник и отдельная буквальная строка пути; здесь таких ссылок нет, поскольку фикстура ещё не создана. Рендер сохраняет шаблон и полный снимок данных. Внешнее действие агента отражается только как переданный результат команды 5, без вымышленного журнала shell.

Проверка сценария: порядок и тексты инструкций совпадают; вход/выход карточки и исполнительской сборки согласованы; базовый контекст не пропущен скрыто; процесс проходит ready → executing → done, план переходит к stop; содержимое временного файла точно ALPHA; итоговое состояние целиком S2. Сессия одна, подагентов нет; предметный результат и диагностический отчёт находятся в разных временных файлах. Повторный полный вход и точечная навигация доступны явно; их исполнение проверяется отдельным сценарием.
