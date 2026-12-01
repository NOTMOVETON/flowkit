# Как восстановить экземпляр `flowkit-dev` из Git?

В корне свежей рабочей копии нужны FlowKit 0.2.1 и точный пакет из `extension` в [манифесте экземпляра](../../instance.yaml). Сейчас это `code-process@0.2.0`, проверенный в локальном коммите `09b008bb826779b2b4e71a53027b68574dc9181f` соседнего `flowkit-code`.

Если соседняя рабочая копия содержит этот релиз, используйте `code_package=../flowkit-code/extension`. Если она уже перешла на другой релиз, извлеките точные исходники из локального коммита:

```bash
code_release=$(mktemp -d)
git -C ../flowkit-code archive 09b008bb826779b2b4e71a53027b68574dc9181f extension |
  tar -xf - -C "$code_release"
code_package="$code_release/extension"
```

Создайте локальный workspace, зарегистрируйте проект и восстановите индекс сохранённых редакций:

```bash
flowkit init .
flowkit install "${code_package:-../flowkit-code/extension}"
flowkit install process/history/core-0.1.5
flowkit install process/history/code-process-0.1.4
flowkit register instance.yaml

map_revision=$(flowkit --format yaml placement context flowkit-dev --role concepts --type core.note@0.2.0 |
  awk '$1 == "map_revision:" { print $2 }')
flowkit material restore flowkit-dev --archive archive --map-revision "$map_revision" \
  --include-ref 6ccc65ba-27ea-463b-a9a2-42d2d55b1508@2 \
  --include-ref 772af9b6-0b1d-43f7-84c8-5e14772c59d3@12
flowkit session open flowkit-dev --context
```

Дополнительные редакции содержат результат и исходное задание завершённой фазы документации. Карта определяет текущие редакции и размещения. Записи только с путём остаются частью карты и не создают архивных редакций. CLI проверяет и индексирует точные исходящие связи и включает их цели. Для чтения прежней редакции используйте `flowkit read flowkit-dev ID@VERSION`.

Исторические поставщики в этом каталоге описывают точные типы и отношения сохранённых шапок: `core.note@0.1.5`, шесть отношений `core.*@0.1.5`, `code-process.concept@0.1.4` и `code-process.contract@0.1.4`. Предметные инструкции, навыки и переходы предоставляет `code-process@0.2.0` вместе с `core@0.2.0`. Общий вход и локальный навык поставляет `core@0.2.1`.

[Устройство экземпляра](../layout.md) · [Контракт восстановления](../knowledge/contracts/technical/18-material-restore.md)
