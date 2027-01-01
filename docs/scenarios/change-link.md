# Что делать, если ссылку не приняли или она больше не нужна?

Если `link` отказал, ничего не изменилось: файлы остаются зарегистрированными, карта — прежней. Исправьте команду и повторите. Лишнюю ссылку убирает `unlink` с теми же аргументами, что у `link`.

Примеры продолжают [запись двух заметок](write-and-link-notes.md): решение `бюджет-задержки` в `robotics.arm` связано с обзором `robotics:обзор-dds@1`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
mkdir -p robotics/обзоры robotics/arm/решения
printf '# Обзор DDS\n\nDDS передаёт сообщения без брокера.\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Бюджет задержки\n\nНа обмен сообщениями отводим 4 мс.\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics обзоры
flowkit register robotics.arm решения
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds@1
-->

## Связи с таким именем нет

Ни одно расширение экземпляра её не определяет. Доступные связи перечислены в ответе и в `flowkit types`.

<!-- run: fails -->
```sh
flowkit link robotics.arm бюджет-задержки depends_on robotics:обзор-dds
```

<!-- output -->
```
error:
  code: unknown_relation
  message: No relation 'depends_on' between robotics.arm and robotics.
  details:
    relation: depends_on
    known:
    - about
    - based_on
...
```

## Цель не зарегистрирована

Сначала зарегистрируйте файл или проверьте имя через `flowkit map`.

<!-- run: fails -->
```sh
flowkit link robotics.arm бюджет-задержки about robotics:обзор-qos
```

<!-- output -->
```
error:
  code: unknown_note
  message: robotics has no note with the id 'обзор-qos'.
...
```

## Другие отказы

| Что не так | Код ошибки |
|---|---|
| ссылка заметки на саму себя | `invalid_request` |
| связь не подходит типам заметок, например связь «от сводок к источникам» между двумя простыми заметками | `relation_mismatch` |
| редакция не хранится | `edition_unavailable` |

Несколько целей в одной команде добавляются все или ни одна. Все правила — [в контракте о ссылках](../contracts/links.md).

## Убрать ссылку

`unlink` убирает ровно ту ссылку, что записана, вместе с редакцией. Редакция, которую больше никто не называет, удаляется.

<!-- run -->
```sh
flowkit unlink robotics.arm бюджет-задержки based_on robotics:обзор-dds@1
```

<!-- output -->
```
instance: robotics.arm
note: бюджет-задержки
path: решения/Бюджет задержки.md
removed:
- robotics:обзор-dds@1
links: {}
deleted_editions:
- robotics:обзор-dds@1
```

Без `@1` команда ответила бы отказом `unknown_link` и перечислила ссылки заметки. Ссылка в тексте остаётся вашей: `unlink` файл не трогает.
