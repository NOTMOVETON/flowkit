# Что показывает flowkit state?

`flowkit state <instance>` показывает все включённые части состояния экземпляра, `flowkit state <instance> <target>` — одну часть, одну запись или одно поле в ней. Части, где записей много, приходят страницами. Всё показанное сессия считает [виденным](field-changed.md), и это позволяет потом это заменить.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
for name in ekf ukf slam; do flowkit set robotics.reading queue.$name title="$name" status=waiting; done
-->

## Страницы

Страница — 100 записей. `--limit` (до 1000) и `--offset` выбирают страницу, для каждой части отдельно. `counts` называет части, из которых что-то не вошло, и число их записей; когда показано всё, `counts` нет. Документ всегда приходит целиком.

<!-- run -->
```sh
flowkit state robotics.reading queue --limit 1 --offset 1
```

<!-- output -->
```
instance: robotics.reading
state:
  queue:
    ukf:
      title: ukf
      status: waiting
counts:
  queue: 3
```

## Закрытые работы

Закрытая работа тоже находится по имени, но только целиком: `works.<name>` её покажет, а `works.<name>.outcome` даст `unknown_record`. В списке всей части закрытых нет.

## Кто ещё здесь

Работы, которые недавно трогала другая сессия, ответ называет в [`open_in_another_session`](work-queue.md). Само чтение следов не оставляет.

## Отказы

| Код | Причина |
|---|---|
| `unknown_record` | Такого имени нет |
| `unknown_part` | Такой части нет; `known` перечисляет имеющиеся |
| `part_disabled` | Экземпляр [выключил эту часть](state-parts.md#часть-которая-экземпляру-не-нужна) |
| `invalid_state` | [Файл части повреждён](state-damage.md) |
