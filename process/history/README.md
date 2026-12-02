# Как восстановить экземпляр `flowkit-dev` из Git?

Нужен установленный FlowKit 0.4.0 и соседний локальный репозиторий `../flowkit-code` с точными коммитами выпусков. Текущий [манифест экземпляра](../../instance.yaml) выбирает `code-process@0.3.4`, а локальный навык поставляет `core@0.3.2`. Предыдущие выпуски кода сохраняют точные типы материалов, исторические инструкции и сведения о старом workflow.

Из корня свежей рабочей копии установите пакеты и зарегистрируйте проект.

```bash
code_releases=$(mktemp -d)
flowkit init .
for release in \
  09b008bb826779b2b4e71a53027b68574dc9181f \
  bdca64cea7c195f6eef140f73c139ba73fdffff0 \
  274fc7600e20cf15c3296b4e3ad4dfbbd2c4ab1e \
  f0198c8a2c1008f50440dd696a8597dba08977d6 \
  9fc3d209bf2892e0afd97198781b6803a1a2dfcd \
  9d8d9dabfc5ef0236a5abdc64dda762ef43e5feb
do
  mkdir "$code_releases/$release"
  git -C ../flowkit-code archive "$release" extension |
    tar -xf - -C "$code_releases/$release"
  flowkit install "$code_releases/$release/extension"
done
flowkit install process/history/core-0.1.5
flowkit install process/history/code-process-0.1.4
flowkit register instance.yaml
```

Восстановите точные редакции, включённые в Git, и их текущие размещения из карты. Цели исходящих связей добавляются к восстановлению автоматически. Для редакции вне текущего размещения чистая копия показывает имя файла архивного снимка. Первоначальные пути таких редакций и журнал вызовов хранит резервная копия исходного SQLite.

```bash
map_revision=$(flowkit --format yaml placement context flowkit-dev --role concepts --type core.note@0.2.0 |
  awk '$1 == "map_revision:" { print $2 }')
revisions=()
while IFS=/ read -r -d '' directory id version file; do
  if [[ $directory == archive && $version =~ ^v[1-9][0-9]*$ && $file == *.md ]]; then
    revisions+=(--include-ref "$id@${version#v}")
  fi
done < <(git ls-files -z -- archive)
flowkit material restore flowkit-dev --archive archive --map-revision "$map_revision" "${revisions[@]}"
flowkit session open flowkit-dev --context
flowkit work history flowkit-dev instruction-model-runtime
```

[Дерево работ](../work/tree.yaml) входит в Git и хранит ревизии работы, точные материалы и данные переноса. Срез `instruction-model-runtime` остаётся в работе. Исходная стадия `awaiting_human`, предъявленный кандидат, оценка и полученные замечания сохранены. Файлы старых слотов в `process/work/states/` доступны для исторической сверки. Команда `flowkit read flowkit-dev ID@VERSION` читает любую восстановленную редакцию.

При обновлении действующего workspace сохраните резервную копию SQLite, манифеста, карты, состояний, планов и архива. Проверьте `workspace inspect` и текущий digest регистрации из `flowkit instances`. Сначала зарегистрируйте старый манифест с добавленным `resources.work_tree: process/work/tree.yaml` и выполните `flowkit work migrate flowkit-dev`. Затем используйте `upgrade preview` и `upgrade apply` с переходом `code-process@0.2.0` → `code-process@0.3.3`, точным кандидатом манифеста и возвращённым `plan_digest`. После установки `core@0.3.2` и `code-process@0.3.4` примените отдельный план перехода `0.3.3` → `0.3.4` с текущим манифестом и его подтверждённым digest.

[Устройство экземпляра](../layout.md) · [Контракт восстановления](../knowledge/contracts/technical/18-material-restore.md)
