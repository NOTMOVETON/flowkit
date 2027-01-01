# Как править подключённое расширение и что будет, если сломать манифест?

Просто правьте файлы в папке: в [рабочем режиме](../concepts/working-mode.md) FlowKit читает их напрямую. Версию поднимать и что-то переустанавливать не нужно. Если правка ломает манифест, отключаются только экземпляры этого расширения, и они возвращаются, как только ошибка исправлена.

## С чего начинаем

Расширение `decisions` из [самого маленького примера](write-smallest-extension.md) подключено папкой, экземпляр называется `choices`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir -p extensions/decisions/instructions
cat > extensions/decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 0.1.0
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
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}'
-->

## Правка действует сразу

Измените текст и откройте навык снова. Тексты, которые сессия уже получала, FlowKit опускает, а `--full` повторяет их.

<!-- run -->
```sh
sed -i 's/Recommend one and/Recommend exactly one and/' extensions/decisions/instructions/decide.md
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}' --full | grep 'exactly one'
```

<!-- output -->
```
3. Recommend exactly one and say what would change your mind.
```

Так работает только подключённая папка. Версия, установленная через `flowkit install`, — это копия. Правка исходной папки ничего в ней не меняет, пока не [установлена новая версия](release-new-version.md). Если исходников у вас нет, [сделайте свою копию](copy-extension.md) и подключите её в пробном проекте.

## Если правка ломает манифест

Экземпляр зависит от папки, поэтому сломанный манифест его отключает. Хватает опечатки в ключе:

<!-- run -->
```sh
sed -i 's/instructions:/instuctions:/' extensions/decisions/extension.yaml
```

<!-- run: fails -->
```sh
flowkit open choices.decide --inputs '{task: "Какой DDS взять?"}'
```

<!-- output -->
```
error:
  code: broken_instance
  message: 'choices is disabled: Invalid fields in skill decide: unknown instuctions; missing instructions.'
...
```

Ту же причину `flowkit status` показывает в `broken`. Отключены только экземпляры этого расширения, остальной проект работает ([сломанные экземпляры](../contracts/broken-instances.md)). Заметки экземпляра остаются на месте. Исправьте ключ, и экземпляр вернётся без повторного подключения:

<!-- run -->
```sh
sed -i 's/instuctions:/instructions:/' extensions/decisions/extension.yaml
flowkit status
```

<!-- output -->
```
...
instances:
- address: choices
  path: choices
  extension: decisions@0.1.0
  description: Решения по роботу
  working: true
broken: []
...
```

Чтобы такую ошибку не увидел агент, запускайте `flowkit validate` после правки манифеста. Сообщение называет поле или файл, который надо исправить, а коды перечислены в [списке отказов для `extension.yaml`](../contracts/extension-validation.md).

## Папка вне проекта

Папке внутри проекта рабочий режим доверяет, потому что проект уже разрешён. Папке в другом месте, например репозиторию рядом с проектом, сначала нужно разрешение человека:

<!-- run -->
```sh
cp -r extensions/decisions ~/decisions-elsewhere
```

<!-- run: fails -->
```sh
flowkit connect ../decisions-elsewhere elsewhere
```

<!-- output -->
```
error:
  code: path_not_approved
  message: 'The working folder /home/you/decisions-elsewhere lies outside the project. A person can approve it with: flowkit approve --path /home/you/decisions-elsewhere'
...
```

Ничего не подключилось. Человек выполняет названную команду один раз, и дальнейшим правкам новое разрешение не нужно. [Операциям](write-operation.md) любой рабочей папки, и внутри проекта тоже, такое же разрешение нужно до первого запуска.
