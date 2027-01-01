# Какой файл отдаёт read по ссылке на заметку?

Тот, что отвечает ссылке: без редакции — то, что лежит в файле сейчас, с `@N` — ровно текст этой редакции. Заодно `read` сравнивает файл с картой. Экземпляр, названный первым, — тот, где вы работаете: он решает, что значит ссылка без адреса и какие ещё экземпляры можно называть. Ссылка имеет вид `[address:]id[@edition]`, см. [ссылки на заметки](note-references.md). Путь здесь, в отличие от `register`, `describe` и `link`, не принимается.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
mkdir -p robotics/обзоры
echo "DDS передаёт сообщения без брокера." > robotics/обзоры/dds.md
echo "На обмен отводим 4 мс." > robotics/arm/бюджет.md
flowkit register robotics обзоры/dds.md --about "Обзор DDS"
flowkit register robotics.arm бюджет.md
-->
<!-- run -->
```sh
flowkit read robotics.arm robotics:dds
```

<!-- output -->
```
ref: robotics:dds
instance: robotics
path: обзоры/dds.md
status: unchanged
id: dds
type: note
about: Обзор DDS
edition: 1
file: /home/you/wiki/robotics/обзоры/dds.md
```

| Поле | Значение |
|---|---|
| `ref` | Ссылка, как она пишется в названном экземпляре |
| `instance` | Экземпляр, которому принадлежит заметка |
| `path` | Путь заметки в нём |
| `status` | `unchanged`, `changed`, `missing` или `moved`, см. [статусы](check-results.md) |
| `id`, `type`, `about`, `links`, `edition`, `on_change` | Запись карты, пустые поля опущены. `links` выглядят как в экземпляре-владельце |
| `current_edition` | Только для ссылки с `@N`: редакция в карте, а `edition` тогда равна N |
| `archived: true` | `file` — сохранённый текст из архива |
| `copy: true` | `file` — копия зарегистрированного текста на этой машине |
| `file` | Абсолютный путь, который надо открыть; нет поля, если открывать нечего |
| `effects` | Что дали [правила на изменение](rule-effects.md), если вызов нашёл правку |

Если файл пропал, проверяется весь экземпляр: перенесённая заметка находится, карта получает новый путь, статус `moved`, а следующий вызов скажет `unchanged`. Заметка, чей файл ушёл в другой экземпляр, здесь `missing`, пока [проверка](notes-changing-instance.md) не передаст её. При `status: changed` ответ описывает состояние файла. Чтобы отличать свои правки от тех, что застала сессия, начните с [первой проверки экземпляра](outside-edits.md#кто-получает-отметку).

## Какой файл назван

| Ссылка | Файл на диске | `file` |
|---|---|---|
| `dds` | Не менялся, изменён или перенесён | Файл заметки, с правкой, если она есть |
| `dds` | Пропал | Нет; спросить владельца или `revert` |
| `dds@N`, N в архиве | Любой | Архивный текст, `archived: true` |
| `dds@N`, N текущая и не в архиве | Не менялся | Файл заметки |
| `dds@N`, N текущая и не в архиве | Изменён или пропал | Копия зарегистрированного текста, `copy: true` |
| `dds@N`, N текущая и не в архиве | Изменён или пропал, и копии нет | Ошибка `edition_unavailable` |
| `dds@N`, любая другая N | Любой | Ошибка `edition_unavailable` |

Разница видна, как только файл поправили:

<!-- run -->
```sh
echo "Проверить на стенде." >> robotics/обзоры/dds.md
flowkit read robotics dds
flowkit read robotics dds@1
```

<!-- output -->
```
...
status: changed
...
edition: 1
file: /home/you/wiki/robotics/обзоры/dds.md
...
status: changed
...
edition: 1
current_edition: 1
copy: true
file: /home/you/wiki/.flowkit/shadow/robotics/dds
```

**Не правьте файл с пометкой `archived` или `copy`.** Первый — единственный текст старой редакции, второй — то, что запишет обратно `revert`.

## Отказы

| Ошибка | Когда | Что делать |
|---|---|---|
| `invalid_note_reference` | Ссылка записана неверно, например путь или текст с пробелами | Взять имя из `map` или `search` |
| `unknown_note` | У экземпляра нет заметки с этим именем | То же; `problems` покажет, не сменился ли адрес |
| `unknown_instance`, `broken_instance` | Адрес не ведёт к экземпляру или ведёт к сломанному | `status` перечисляет адреса и сломанное |
| `not_visible` | Экземпляру нельзя пользоваться заметками этого расширения | См. [видимость](visibility.md) |
| `edition_unavailable` | Текст этой редакции не хранится | См. [сохранение редакций](editions.md) |

<!-- run: fails -->
```sh
flowkit read robotics.arm dds
```

<!-- output -->
```
error:
  code: unknown_note
  message: robotics.arm has no note with the id 'dds'.
  details:
    reference: dds
    address: robotics.arm
```

То же имя из окружающего экземпляра нашлось бы. Лежать внутри `robotics` не значит видеть его заметки как свои.
