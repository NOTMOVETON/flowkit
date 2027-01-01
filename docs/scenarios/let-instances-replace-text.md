# Как дать владельцу заменить часть моей инструкции?

Дайте этой части имя. Вместо одного файла объявите именованные части в `assemblies` манифеста `extension.yaml` и перечислите их имена в `instructions` навыка. Тогда владелец экземпляра может поставить на место любого имени свой текст в `instance.yaml` или дописать текст в конец, не трогая расширение. Часть без своего имени отдельно заменить нельзя.

Пример: вы ждёте, что команды будут по-разному понимать критерии решения: одной важны трудозатраты и риск, другой задержка. Сам метод должен остаться тем же.

## С чего начинаем

Есть папка `extensions/decisions`: метод в `instructions/decide.md` и постановка в `contracts/question.yaml` с главным полем `question` и настройкой `depth` ([постановка и результат](define-brief-and-result.md)).

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/contracts
cat > extensions/decisions/contracts/question.yaml <<'Y'
required: [question]
properties:
  question: What has to be decided
  context: The situation, what we see, what we expect, what was tried
  depth: {type: string, enum: [quick, normal, deep], description: How far to compare}
system:
  mode: call.mode
settings:
  depth: normal
Y
cat > extensions/decisions/instructions/decide.md <<'Y'
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
Y
-->

## Назвать части

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
entry: order

assemblies:
  order: {text: "Collect questions first, then decide them one by one with the skill `decide`."}
  method: {file: instructions/decide.md}
  criteria: {text: "Compare by effort, risk and how hard it is to go back."}
  answer: {text: "Answer to \"{{task.question}}\": the recommendation first, then the reasons."}

skills:
  decide:
    description: Compare the options for one question and recommend one
    inputs: contracts/question.yaml
    instructions: [core.framing, method, criteria, answer, core.write_note]
```

Агент получает тексты в порядке списка. Что здесь использовано:

- `{text: ...}` — сам текст, `{file: ...}` — файл Markdown из расширения, `{assemble: [names]}` — список других имён. Строка с окончанием `.md` — это короткая запись `file`, другая строка или список — короткая запись `assemble`.
- `core.<name>` вставляет текст Core: `core.flowkit` (как работать с FlowKit), `core.behaviour` (что агент решает сам и как отвечает), `core.framing` (что делать с постановкой, состоит из `core.brief_form` и `core.judge_brief`), `core.write_note` (как написать и зарегистрировать заметку), `core.frame`, `core.initialize`. Включайте их, а не пересказывайте.
- `entry` — текст, который получает каждая сессия при входе в экземпляр. Оставьте в нём только порядок работы.
- `{{task.question}}` вставляет поле постановки. Поле без значения видно как `[task.context not supplied]`, значение из нескольких строк вставляется как JSON. Постановка целиком и так показана над инструкциями, поэтому подстановки нужны только там, где значение требуется в предложении. У `entry` постановки нет, и подстановок он не принимает.

Все формы, в том числе [показывающая состояние](remember-state.md), и пределы описаны в [`extension.yaml`](../contracts/extension-texts.md).

Называйте части по назначению (`criteria`, `answer`, `delivery`), а не по месту. Эти имена входят в интерфейс расширения: [их переименование ломает замены владельцев](replacement-limits.md).

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
flowkit open choices --full
```

<!-- output -->
```
valid: true
extension: decisions@1.0.0
...
# choices

Extension: decisions@1.0.0, working folder
Folder: `/home/you/wiki/choices`

Решения по роботу

Collect questions first, then decide them one by one with the skill `decide`.

## Skills

- `choices.decide` — Compare the options for one question and recommend one
```

## Владелец меняет свой экземпляр

Команде `choices` важны задержка и надёжность, цену ошибки она хочет видеть названной, а заметки хранит по-своему. Владелец пишет это в файл экземпляра и в файл рядом:

<!-- file: choices/instance.yaml -->
```yaml
format: 1
extension: decisions
description: Решения по роботу
settings: {depth: quick}
skills:
  decide:
    add: Для каждого варианта назови цену ошибки.
    replace:
      criteria: {text: "Сравнивай по задержке и по надёжности."}
      core.write_note: {file: rules/notes.md}
```

<!-- file: choices/rules/notes.md -->
```markdown
Запиши решение в `decided/` и зарегистрируй его с типом `note`.
```

- `replace` ставит текст на место имени; `file` — путь от папки экземпляра.
- `add` — текст, который идёт после инструкций расширения.
- `settings` меняет значение `depth` по умолчанию.

```mermaid
flowchart TB
    a["core.framing<br/>из расширения"] --> b["method<br/>из расширения"]
    b --> c["вместо criteria<br/>текст владельца"]
    c --> d["answer<br/>из расширения"]
    d --> e["вместо core.write_note<br/>файл владельца"]
    e --> f["add владельца<br/>в конце"]
```

Так складываются инструкции навыка в `choices`. Замена встаёт на место имени, поэтому порядок списка сохраняется, а добавка идёт последней.

Подходят ли эти правила расширению, говорит `flowkit rules <instance> --check`:

<!-- run -->
```sh
flowkit rules choices --check
```

<!-- output -->
```
instance: choices
file: /home/you/wiki/choices/instance.yaml
valid: true
problems: []
```

Без `--check` команда `flowkit rules choices` показывает [действующие значения и их источники](../contracts/local-rules-check.md). Теперь откройте навык.

<!-- run -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?"}'
```

<!-- output -->
```
...
## Instructions

When these texts disagree, the later one wins: the instructions of the extension, then those of the calling skill, then the user rules for the extension, then the rules of the instance and of its repository, then the instructions of the assignment.

### From the extension `decisions`

## The brief
...
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.

Сравнивай по задержке и по надёжности.

Answer to "Какой DDS взять?": the recommendation first, then the reasons.

Запиши решение в `decided/` и зарегистрируй его с типом `note`.

### Rules of the instance `choices`

Для каждого варианта назови цену ошибки.
```

Цель достигнута: критерии и способ хранить заметку задал владелец, метод и форму ответа — вы, а папка расширения не менялась. Другие экземпляры `decisions` получают ваши тексты.

Что владелец заменить не может и что ломает его замены, описано в [границах замены](replacement-limits.md).
