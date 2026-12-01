# Как восстановить экземпляр `flowkit-dev` из Git?

В корне свежей рабочей копии нужен установленный FlowKit текущей версии и соседний локальный пакет `../flowkit-code/extension` версии `0.2.0`. Эти команды создают локальный workspace, регистрируют проект и восстанавливают индекс сохранённых редакций.

```bash
flowkit init .
flowkit install ../flowkit-code/extension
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

Дополнительные редакции содержат результат и исходное задание завершённой фазы документации. Текущие редакции входят в восстановление через карту. CLI проверяет и индексирует точные исходящие связи и включает их цели. Для чтения прежней редакции используйте `flowkit read flowkit-dev ID@VERSION`.

Исторические поставщики в этом каталоге описывают точные типы и отношения сохранённых шапок: `core.note@0.1.5`, шесть отношений `core.*@0.1.5`, `code-process.concept@0.1.4` и `code-process.contract@0.1.4`. Текущие инструкции, навыки и переходы предоставляет `code-process@0.2.0` вместе с `core@0.2.0`.

[Устройство экземпляра](../layout.md) · [Контракт восстановления](../knowledge/contracts/technical/18-material-restore.md)
