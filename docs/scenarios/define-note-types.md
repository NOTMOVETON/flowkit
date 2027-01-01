# Как объявить типы заметок, связи и первые папки?

Объявите их в `extension.yaml`. `types` говорит, что это за заметка, когда её заводить и по какому шаблону писать. `relations` говорит, что значит ссылка и куда она смотрит. `layout` называет папки, с которыми начинает новый экземпляр. Всё это нужно, только когда агенты должны такие заметки находить, связывать по правилу или обращаться с ними иначе. В остальных случаях хватает `core.note` — простой заметки, которая есть в каждом экземпляре.

Пример: вы хотите, чтобы каждое решение лежало отдельной заметкой, чтобы агенты находили решения проекта и видели, какое из них заменило какое.

## С чего начинаем

Расширение подключено папкой как `choices`, в нём один навык `decide`. Своих типов у него пока нет.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions extensions/decisions/templates
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md
Y
cat > extensions/decisions/instructions/decide.md <<'Y'
# Decide

1. Name the options, including "change nothing".
2. Compare them by what matters here, with evidence.
3. Recommend one and say what would change your mind.
Y
flowkit connect ./extensions/decisions choices --description "Решения по роботу"
-->

## Тип, шаблон, связь и папка

Шаблон задаёт вид новой заметки. Это обычный файл Markdown без шапки:

<!-- file: extensions/decisions/templates/decision.md -->
```markdown
# What was decided

## Why

## What was rejected, and why
```

<!-- file: extensions/decisions/extension.yaml -->
```yaml
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons

assemblies:
  method: {file: instructions/decide.md}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: [method, core.write_note]

types:
  decision:
    description: One decision with its reasons and the options that were rejected
    when: A question was decided
    template: templates/decision.md

relations:
  replaces: {description: "The source is in force instead of the target. From the new decision to the old one.", from: [decision], to: [decision]}

layout:
  decided: Decisions, one note for each
```

- **`types`.** `description` говорит, что такое заметка этого типа, и оно обязательно. `when` подсказывает агенту, когда выбрать этот тип. `template` — файл расширения с образцом. У типа можно ещё указать, что происходит, [когда такая заметка меняется](react-to-changed-note.md).
- **`relations`.** `description` обязательно: напишите, что значит ссылка и в какую сторону она смотрит. `from` и `to` перечисляют типы, которые могут стоять на двух концах: ваши и `core.note`. Без них связь соединяет любые заметки.
- **`layout`.** Папка и то, что в неё кладут.

Точные правила — в [описании `extension.yaml`](../contracts/extension-types-and-state.md).

Теперь у навыка два текста: метод и `core.write_note` из Core, чтобы агент знал, как написать и зарегистрировать заметку. В списке стоят имена, поэтому файл метода [получил имя](let-instances-replace-text.md) в `assemblies`.

Тип ничего не говорит о папках: `decision` может лежать в экземпляре где угодно, а в папке могут быть любые типы. В Core уже есть связи `based_on`, `part_of`, `requires`, `refines`, `illustrates` и `about`. Добавляйте свою только для смысла, которого среди них нет. Имена Core занять нельзя: ни связь, ни тип `note`.

## Что теперь предлагает экземпляр

<!-- run -->
```sh
flowkit validate extensions/decisions
flowkit types choices
```

<!-- output -->
```
valid: true
...
types:
- decision
relations:
- replaces
state: []
instance: choices
types:
- name: note
  defined_by: core
...
- name: decision
  defined_by: decisions
  description: One decision with its reasons and the options that were rejected
  when: A question was decided
  template: /home/you/wiki/extensions/decisions/templates/decision.md
relations:
...
- name: replaces
  defined_by: decisions
  description: The source is in force instead of the target. From the new decision to the old one.
  from:
  - decisions.decision
  to:
  - decisions.decision
```

Агент читает `flowkit types <instance>` перед тем, как писать заметку: там типы с шаблонами и связи с направлениями.

## Начальные папки получают только новые экземпляры

`layout` копируется в карту при подключении и больше не применяется. `choices` подключён раньше, чем появились начальные папки, поэтому папки у него нет:

<!-- run -->
```sh
flowkit map choices
```

<!-- output -->
```
instance: choices
folder: choices
folders: []
files: []
```

А у нового экземпляра она есть:

<!-- run -->
```sh
flowkit connect ./extensions/decisions more --description "Решения по софту"
flowkit map more
```

<!-- output -->
```
...
instance: more
folder: more
folders:
- path: decided
  about: Decisions, one note for each
  files: 0
files: []
```

Карта только описывает папку, на диске она не создаётся: её заводит тот, кто пишет первое решение. Переход на новую версию изменённый `layout` тоже не применяет, а лишь называет разницу владельцу в `layout_changes`.

Дальше папками распоряжается владелец экземпляра: переименовывает, описывает другие и кладёт заметки куда хочет. Поэтому навык не должен полагаться на путь `decided/`. Пусть читает карту через `flowkit map` и выбирает папку по описанию.

## Что меняется потом

Владелец экземпляра может добавить свои типы в `types` файла `instance.yaml`, но ваши изменить не может ([местные правила](../contracts/local-rules.md)).

Переименовать или убрать тип в новой версии — это ломающее изменение. Тип и концы связи FlowKit проверяет только при регистрации и при создании ссылки. Уже существующие заметки и ссылки хранят старое имя; `flowkit problems` перечисляет их в `unknown_types` и `unfit_links`. Когда имена типов и связей уже в ходу, не меняйте их. Для нового смысла добавьте новое имя.

Как писать заметки этих типов, связывать их и что FlowKit при этом отклоняет, показано в [записи типизированных заметок](write-typed-notes.md).
