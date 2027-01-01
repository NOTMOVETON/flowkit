# Как удалить заметку или вернуть удалённый файл?

Само удаление файла ещё ничего не говорит о заметке: FlowKit сообщает, что она пропала, и дальше выбираете вы. `revert` возвращает последний зарегистрированный текст, `forget` убирает заметку из карты.

```mermaid
flowchart TB
    rm["Файла заметки нет"] --> ask{"Это ошибка?"}
    ask -->|"да"| revert["revert: файл восстановлен"]
    ask -->|"нет"| used{"На заметку ссылаются?"}
    used -->|"да"| unlink["Убрать ссылки"]
    used -->|"нет"| forget["forget: заметка<br>ушла из карты"]
    unlink --> forget
```

Решает владелец, агент выполняет. Обзор `обзор-dds` лежит в `robotics/статьи/DDS.md`, и решение `бюджет-задержки` из `robotics.arm` ссылается на него связью `based_on`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор"
mkdir -p robotics/статьи robotics/arm/решения
printf '# Обзор DDS\n\nDDS без брокера.\nПроверено на CycloneDDS.\n' > robotics/статьи/DDS.md
printf '# Бюджет задержки\n\nНа обмен 4 мс.\n' > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics статьи/DDS.md --id обзор-dds
flowkit register robotics.arm решения
flowkit link robotics.arm бюджет-задержки based_on robotics:обзор-dds
-->

## Файл пропал

Агент спрашивает вас, что вы имели в виду.

<!-- run -->
```sh
rm robotics/статьи/DDS.md
flowkit check robotics
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 0
  missing:
  - path: статьи/DDS.md
    id: обзор-dds
```

## Это была ошибка

`revert` записывает зарегистрированный текст обратно из копии, которую FlowKit держит на этой машине:

<!-- run -->
```sh
flowkit revert robotics обзор-dds
cat robotics/статьи/DDS.md
```

<!-- output -->
```
instance: robotics
notes:
- path: статьи/DDS.md
  status: reverted
# Обзор DDS

DDS без брокера.
Проверено на CycloneDDS.
```

Без этой копии, например в свежем клоне, `revert` отвечает отказом `no_shadow`, а текст есть в git.

## Заметку и правда удаляют

Агент убирает её из карты командой `forget`. Пока на заметку что-то ссылается, команда отказывает:

<!-- run: fails -->
```sh
flowkit forget robotics обзор-dds
```

<!-- output -->
```
error:
  code: note_in_use
  message: обзор-dds is used by robotics.arm:бюджет-задержки (based_on). Remove these references first, with unlink or set <part>.<work> materials-=обзор-dds, or use force to leave them without a note.
...
```

Ничего не изменилось. Уберите ссылки, затем забудьте заметку:

<!-- run -->
```sh
flowkit unlink robotics.arm бюджет-задержки based_on robotics:обзор-dds
rm robotics/статьи/DDS.md
flowkit forget robotics обзор-dds
```

<!-- output -->
```
...
instance: robotics
path: статьи/DDS.md
id: обзор-dds
forgotten: true
file_exists: false
```

Заметка ушла из карты вместе с копией и редакциями, которые больше никто не закрепляет.

- `forget` файл не удаляет. Для заметки с существующим файлом он отвечает `file_exists: true`, и файл снова не зарегистрирован.
- `--force` забывает заметку, на которую ещё ссылаются. Эти ссылки станут вести в никуда, и их перечислит [`problems`](tidy-notes.md).
- Перед удалением заметки или чего-либо из архива агент спрашивает вас.
