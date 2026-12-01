# Разработка FlowKit

`flowkit-dev` находится в корне checkout FlowKit. Здесь разрабатываются локальный CLI, движок, встроенный core и проверочные пакеты. Продуктовый канон и контракты опубликованы в `process/knowledge/`, ход работ и доказательства проверок находятся в `process/work/`.

Вход CLI находится в `flowkit/cli.py`, его реализация и публичные операции в `flowkit/runtime/cli.py` и `flowkit/runtime/dispatch.py`. Сборка контекста реализована в `flowkit/runtime/assembly.py`, запись рабочих ресурсов и материалов в `flowkit/runtime/state.py`, `flowkit/runtime/work.py`, `flowkit/runtime/roadmaps.py` и `flowkit/runtime/materials.py`. Встроенные релизы находятся в `flowkit/bundled/core-0.2.1/` для общего входа и в `flowkit/bundled/core/` для совместимых пакетов. Сценарные фикстуры находятся в `tests/fixtures/v2/`.

Точная версия кодового процесса устанавливается из соседнего локального checkout `../flowkit-code/extension`. Используйте установленный `flowkit` из `PATH`. Из корня workspace начните с `flowkit session open flowkit-dev --context`. Из другого каталога используйте `flowkit --workspace <путь-к-workspace> session open flowkit-dev --context` и передавайте `--workspace <путь-к-workspace>` перед подкомандой при последующих вызовах. С состоянием и материалами работайте через зарегистрированный экземпляр.

Проверяйте изменения с `uv run --locked pytest -q`.
