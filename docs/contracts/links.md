# Что гарантирует FlowKit о ссылках между заметками?

`flowkit link <instance> <note> <relation> <target>...` записывает ссылку в карту, только если связь известна одной из двух сторон, соединяет заметки этих типов, а каждая цель существует и доступна из экземпляра. Записываются все цели вызова или ни одна. Цель названа постоянным именем, поэтому ссылка переживает переименование и перенос файла. [Ссылки в *тексте*](text-links.md) только сравниваются с картой: они ничего не блокируют, и FlowKit не превращает их в ссылки карты.

Почему ссылок два вида, объясняет [заметка о ссылке](../concepts/link.md).

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
echo "DDS передаёт сообщения без брокера." > robotics/dds.md
echo "На обмен отводим 4 мс, см. [обзор](../dds.md)." > robotics/arm/бюджет.md
flowkit register robotics dds.md --about "Обзор DDS"
flowkit register robotics.arm бюджет.md
flowkit link robotics.arm бюджет based_on robotics:dds
```

<!-- output -->
```
note: бюджет
path: бюджет.md
added:
- robotics:dds
links:
  based_on:
  - robotics:dds
```

## Из чего состоит ссылка

**Источник** — заметка названного первым экземпляра, по пути или имени. Добавлять и снимать ссылки можно только у его заметок; чтобы поставить обратную, назовите другой экземпляр. **Цель** — ссылка вида `[address:]id[@edition]`, см. [ссылки на заметки](note-references.md). Цель того же экземпляра хранится без адреса, как бы вы её ни написали: `robotics.arm:x` внутри `robotics.arm` становится `x`.

Цель без редакции следует за изменениями заметки. С `@N` ссылка **закреплена** на одном тексте, и он [сохраняется](editions.md). Ссылка на заметку и закреплённая ссылка на неё же — две разные ссылки, они могут стоять рядом.

В ответе: `note`, `path`, `links` со всеми ссылками источника, `added` с новыми и `archived_editions`, если ради закрепления скопирован текст. Уже существующая ссылка даёт `added: []` и не считается ошибкой, поэтому вызов можно повторять.

## Какие связи подходят

Связь может объявить Core, расширение источника или расширение цели; экземпляр своих объявить не может. [`types`](looking-up-notes.md) показывает связи Core и расширения одного экземпляра.

Объявление может ограничить типы по сторонам через `from` и `to`; связи Core соединяют любые две заметки. Проверяется тип каждой заметки в этот момент. Если оба расширения объявляют связь с одним именем, достаточно, чтобы подошло одно объявление.

<!-- setup
flowkit approve --path ~/flowkit/examples/extensions/reading-list
-->

У расширения-примера `reading-list` есть связь `summarises`, от `summary` к `source`:

<!-- run: fails -->
```sh
flowkit connect ../flowkit/examples/extensions/reading-list reading
mkdir reading/sources reading/summaries
echo "Спецификация DDS 1.4" > reading/sources/spec.md
echo "Главное из спецификации" > reading/summaries/spec.md
flowkit register reading sources/spec.md --type source --id spec
flowkit register reading summaries/spec.md --type summary --id конспект
flowkit link reading конспект summarises spec
flowkit link reading spec summarises конспект
```

<!-- output -->
```
error:
  code: relation_mismatch
  message: The relation summarises does not join reading-list.source to reading-list.summary.
  details:
    relation: summarises
    types:
      from: reading-list.source
      to: reading-list.summary
    allowed:
    - from:
      - reading-list.summary
      to:
      - reading-list.source
```

Первый `link` принят, второй соединяет те же заметки в обратную сторону. Ограничение проверяется только при добавлении. Если тип заметки потом изменят, её ссылки остаются, а `problems` перечисляет те, что больше не подходят, в `unfit_links`.

## Чему `link` отказывает

| Ошибка | Когда | Что делать |
|---|---|---|
| `not_registered` | Источника нет в карте экземпляра | `register` |
| `invalid_note_reference` | Цель не вида `[address:]id[@edition]`, например путь | Взять имя |
| `unknown_instance`, `broken_instance` | Адрес не называет подключённого экземпляра или называет сломанный | Исправить адрес или починить экземпляр |
| `not_visible` | Экземпляр исключил расширение экземпляра цели | Изменить `extensions` в `instance.yaml`, см. [видимость](visibility.md) |
| `unknown_note` | У экземпляра цели нет заметки с таким именем | Найти через `map` или `search` |
| `edition_unavailable` | Текст названной редакции не хранится | Закрепить текущую или поставить без номера |
| `invalid_request` | Заметка ссылалась бы на себя | Назвать другую |
| `unknown_relation` | Её не объявляют ни Core, ни эти два расширения; `known` перечисляет известные | Выбрать из них |
| `relation_mismatch` | Типы не подходят; `allowed` говорит, какие подошли бы | Другая связь или исправить тип через `describe` |

После отказа карта и архив остаются как были, даже если неверной была одна из нескольких целей:

<!-- run: fails -->
```sh
flowkit link robotics.arm бюджет about robotics:dds robotics:mqtt
```

<!-- output -->
```
error:
  code: unknown_note
  message: robotics has no note with the id 'mqtt'.
  details:
    reference: robotics:mqtt
    address: robotics
```

Ссылок на заметки другого проекта нет: назвать его в ссылке нечем. Ссылки на веб-страницы пишут в тексте.

## Снять ссылку

`flowkit unlink <instance> <note> <relation> <target>...` убирает ровно названные ссылки, все или ни одной. Цели не обязательно существовать, поэтому ведущую в никуда ссылку снять всегда можно. Писать надо ту ссылку, что хранится, с редакцией, если она есть: `robotics:dds` не снимает `robotics:dds@1`. Ссылка, которой нет, даёт `unknown_link`, а `details.links` показывает имеющиеся. В ответе `removed` и, когда закрепление было последним, `deleted_editions`.

`link` и `unlink` меняют только карту. Редакция не растёт и никому не сообщается: ссылка говорит о рассуждении источника, а не о его тексте.

## Чего никто не гарантирует

- Что источник и цель согласны. Ссылка говорит то, что кто-то заявил. Когда цель меняется, ссылающимся [сообщают](dependents.md).
- Что ссылка всегда куда-то ведёт. `forget --force`, `disconnect` и смена адреса оставляют ссылки без заметки. Они остаются в карте и попадают в отчёт.
- Что родственные заметки связаны. `problems` называет заметки без единой ссылки в карте `isolated`, и это может быть правильно.

Карта, слитая git или поправленная человеком, может содержать любую правильно записанную ссылку: такая видна с полем `problem` в [`links`](looking-up-notes.md#links-показывает-ссылки-одной-заметки) и в `dangling_links` у [`problems`](problems.md), а карту не ломает.

Гарантия нарушена, если отклонённый `link` изменил карту или архив, если вызов добавил только часть целей или переименование файла изменило ссылку в карте.
