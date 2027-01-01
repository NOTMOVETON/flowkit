# Как выпустить следующую версию расширения?

Поднимите `version` командой `flowkit extension-version` и выпустите новый тег. Тот же номер с другим содержимым установить нельзя, а установка новой версии не меняет ни один проект, пока его не обновят командой `upgrade`. Источник, записанный у людей, должен и дальше давать ту версию и те файлы, с которыми они работают.

Пример: расширение `decisions` 1.0.0 подключено в вики из копии `vendor/decisions`.

<!-- setup
mkdir -p ~/methods/decisions/instructions ~/methods/decisions/operations ~/methods/decisions/contracts && cd ~/methods
printf '# Decide\n\nCompare the options and recommend one.\n' > decisions/instructions/decide.md
printf 'properties: {}\n' > decisions/contracts/nothing.yaml
printf 'required: [count]\nproperties: {count: {type: integer, description: Open questions}}\n' > decisions/contracts/count.yaml
printf 'import json, sys\njson.dump({"result": {"count": 0}}, sys.stdout)\n' > decisions/operations/count.py
cat > decisions/extension.yaml <<'Y'
format: 2
id: decisions
version: 1.0.0
description: Prepare decisions and record them with their reasons
requires: {core: ">=1.0"}

skills:
  decide:
    description: Compare the options for one question and recommend one
    instructions: instructions/decide.md

operations:
  count:
    description: Count the open questions
    inputs: contracts/nothing.yaml
    outputs: contracts/count.yaml
    handler: operations/count.py
Y
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
mkdir vendor && cp -r ~/methods/decisions vendor/
flowkit install ./vendor/decisions
flowkit connect decisions choices --description "Решения по роботу"
git add -A && git commit -qm "Project"
-->

## Новый номер обязателен

Измените текст и попробуйте установить под тем же номером:

<!-- run: fails -->
```sh
cd ~/wiki
sed -i 's/recommend one\./recommend exactly one./' vendor/decisions/instructions/decide.md
flowkit install ./vendor/decisions
```

<!-- output -->
```
...
error:
  code: version_conflict
  message: decisions@1.0.0 is already installed with other content. Publish a new version or uninstall it first.
...
```

Выпуски различаются по `version`. Сначала посмотрите, какой номер получится после `--bump patch`:

<!-- run -->
```sh
flowkit extension-version vendor/decisions --bump patch --check
```

<!-- output -->
```
from: decisions@1.0.0
extension: decisions@1.0.1
folder: vendor/decisions
valid: true
changed: false
```

Папка осталась на 1.0.0. Уберите `--check`, чтобы записать 1.0.1, затем установите версию и обновите проект:

<!-- run -->
```sh
cd ~/wiki
flowkit extension-version vendor/decisions --bump patch
flowkit install ./vendor/decisions
flowkit upgrade decisions
git add -A && git commit -qm "decisions 1.0.1"
```

<!-- output -->
```
from: decisions@1.0.0
extension: decisions@1.0.1
folder: vendor/decisions
valid: true
changed: true
...
status: installed
...
extension: decisions
from: 1.0.0
to: 1.0.1
status: upgraded
instances:
- instance: choices
  migrated: false
...
```

После `upgrade` в `flowkit.yaml` стоит 1.0.1. Правила выбора номера и отказы перечислены в [контракте команд автора](../contracts/extension-authoring.md). Если изменилась форма состояния, версии нужен ещё [перенос состояния](migrate-state.md). Предупредите владельцев, чтобы посмотрели, что они заменяли в ваших инструкциях ([обновление проекта](upgrade-extension.md)).

## Источник, ушедший вперёд, перестаёт восстанавливаться

Проект всё ещё на 1.0.1, а в папке уже 1.1.0. При восстановлении `sync` отказывается установить такую копию.

<!-- run: fails -->
```sh
cd ~/wiki
flowkit extension-version vendor/decisions --to 1.1.0
git commit -qam "The folder moved on"
export FLOWKIT_HOME=$(mktemp -d)
git clone -q ~/wiki ~/later && cd ~/later
flowkit allow
flowkit sync
```

<!-- output -->
```
...
error:
  code: sync_failed
  message: 'Could not restore: decisions.'
...
        code: source_mismatch
        message: Expected decisions@1.0.1, but the source provides decisions@1.1.0.
...
```

Если версия осталась прежней, но изменились файлы, `sync` тоже откажет с `source_mismatch` при [проверке контрольной суммы](../contracts/extension-sources.md#те-же-ли-файлы-на-другой-машине). Несовпадение бывает и с git-адресом без `@`: он даёт самый новый коммит, и после вашего следующего выпуска старый уже никто не восстановит. Поэтому называйте тег в каждой команде, которую публикуете, и никогда не передвигайте тег, которым кто-то мог воспользоваться.

Первый выпуск — [как раздать расширение](publish-extension.md).
