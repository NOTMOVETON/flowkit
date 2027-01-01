# Что владелец не может заменить и что ломает его замены?

Заменить можно только имя, которое инструкции этого навыка называют прямо. Кусок внутри текста Core, `entry`, вход и результат навыка недоступны. Имя, которое заменил владелец, нельзя переименовать или убрать без последствий: его экземпляр перестанет подходить расширению.

## С чего начинаем

Расширение `decisions` с [именованными текстами](let-instances-replace-text.md), и владелец экземпляра `choices` уже заменил `criteria` и `core.write_note`.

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
cat > extensions/decisions/extension.yaml <<'Y'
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
Y
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
mkdir -p choices/rules
cat > choices/instance.yaml <<'Y'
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
Y
printf 'Запиши решение в `decided/` и зарегистрируй его с типом `note`.\n' > choices/rules/notes.md
-->

## До чего замена не достаёт

Замена действует на один навык одного экземпляра и только на имена, которые называют его инструкции. Наш навык берёт `core.framing`, а тот внутри Core состоит из `brief_form` и `judge_brief`. Владелец может заменить `core.framing` целиком, но не кусок внутри:

<!-- run -->
```sh
sed -i 's/core.write_note: .*/core.write_note: {file: rules\/notes.md}\n      brief_form: {text: "Коротко."}/' choices/instance.yaml
flowkit rules choices --check
```

<!-- output -->
```
instance: choices
file: /home/you/wiki/choices/instance.yaml
valid: false
problems:
- code: invalid_replacement
  message: Skill decide does not use an assembly 'brief_form'.
  details:
    field: skills decide replace
    assembly: brief_form
    used:
    - answer
    - core.framing
    - core.write_note
    - criteria
    - method
```

Пока такая строка в файле, экземпляр отключён. Уберите её:

<!-- run -->
```sh
sed -i '/brief_form/d' choices/instance.yaml
```

Есть и другие границы. `replace` не меняет `entry`. Владелец не может изменить вход и результат навыка, смысл ваших типов и связей и код операций ([какой текст побеждает](../contracts/local-rules.md)). Если командам нужно отличаться и здесь, это настройка в контракте или другой навык.

## Переименование части ломает экземпляр владельца

Пусть вы переименовали `criteria` в `measures`. Само расширение по-прежнему верно:

<!-- run -->
```sh
sed -i 's/^  criteria:/  measures:/; s/method, criteria,/method, measures,/' extensions/decisions/extension.yaml
flowkit validate extensions/decisions
```

<!-- output -->
```
valid: true
...
```

Но экземпляр, который заменял `criteria`, ему больше не подходит и отключён, пока его файл не изменят:

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{question: "Какой DDS взять?"}'
```

<!-- output -->
```
error:
  code: broken_instance
  message: 'choices is disabled: Skill decide does not use an assembly ''criteria''.'
...
```

`flowkit rules choices --check` показывает имена, которые навык использует сейчас. Владелец пишет `measures`, и из заметок ничего не пропадает:

<!-- run -->
```sh
sed -i 's/^      criteria:/      measures:/' choices/instance.yaml
flowkit rules choices --check
```

<!-- output -->
```
...
valid: true
problems: []
```

Это случилось сразу, потому что проект читает вашу папку. В проекте с установленной версией само ничего не ломается: `flowkit upgrade` на версию с новым именем отклоняется с `upgrade_failed`, и экземпляр остаётся на старой, пока владелец не поправит файл.

Поэтому переименованный или удалённый именованный текст — это всё равно что удалённое поле контракта. Такое изменение выпускают [новой версией](publish-extension.md) и предупреждают владельцев. Новый текст под прежним именем ничего не ломает: `flowkit upgrade` перечисляет заменённые части, которые изменились между двумя версиями, чтобы владелец их сравнил ([переход на новую версию](../contracts/upgrading-extensions.md)).

## Опечатка в подстановке

Её, наоборот, находят ещё до того, как расширением кто-то воспользуется:

<!-- run: fails -->
```sh
sed -i 's/{{task.question}}/{{task.qestion}}/' extensions/decisions/extension.yaml
flowkit validate extensions/decisions
```

<!-- output -->
```
error:
  code: invalid_template
  message: 'skill decide instructions: answer uses ''task.qestion'', which the contract does not declare.'
...
```
