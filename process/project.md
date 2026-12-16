# Разработка FlowKit

`flowkit-dev` находится в корне checkout FlowKit. Здесь разрабатываются локальный CLI, движок, встроенный core и проверочные пакеты. Продуктовый канон и контракты опубликованы в `process/knowledge/`, ход работ и доказательства проверок находятся в `process/work/`.

Вход CLI находится в `flowkit/cli.py`, его реализация и публичные операции в `flowkit/runtime/cli.py` и `flowkit/runtime/dispatch.py`. Сборка контекста реализована в `flowkit/runtime/assembly.py`, запись рабочих ресурсов и материалов в `flowkit/runtime/state.py`, `flowkit/runtime/work.py`, `flowkit/runtime/roadmaps.py` и `flowkit/runtime/materials.py`. Встроенные релизы и версия для нового workspace перечислены в `flowkit/bundled/catalog.yaml`. Точный пакет действующего проекта определяют регистрация и `instance.yaml`, не соседний checkout. Сценарные входы находятся в `tests/fixtures/`. [Модель пространств](knowledge/concepts/flowkit.md) и [статус поставки](work/proposals/spaces/status.md) отделяют целевое поведение от действующего CLI.

Точная версия кодового процесса устанавливается из соседнего локального checkout `../flowkit-code/extension`. Используйте установленный `flowkit` из `PATH`. Из корня workspace начните с `flowkit session open flowkit-dev --context`. Из другого каталога используйте `flowkit --workspace <путь-к-workspace> session open flowkit-dev --context` и передавайте `--workspace <путь-к-workspace>` перед подкомандой при последующих вызовах. С состоянием и материалами работайте через зарегистрированный экземпляр.

Сначала разберите текущий запрос, а не первую открытую работу в списке. Найдите действующее правило и затронутые примеры. При расхождении покажите различающий случай, предложите решение и уточните только то, что влияет на результат. Самостоятельно выбирайте существующую заметку, роль и путь. Не выдавайте предложение за принятое решение. Правку неизвестного происхождения покажите при обращении к материалу и спросите, как с ней поступить; не затирайте файл. [Границы инициативы](knowledge/contracts/semantic/initiative.md)

Проверяйте изменения с `uv run --locked pytest -q`.
