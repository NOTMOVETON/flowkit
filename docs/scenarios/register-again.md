# Что будет, если зарегистрировать папку ещё раз после правок?

Новые файлы зарегистрируются, неизменённые посчитаются `unchanged`, а правку, которую сделала не эта сессия, регистрация папки никогда не примет за вас. Такие файлы она перечислит в `changed_outside`.

Здесь `robotics` после [переноса готовых заметок](import-notes.md): заметки зарегистрированы, `build/**` и `*.log` отсеяны. Кто-то (вы в редакторе или другая программа) меняет зарегистрированную заметку и появляется новый файл. Позже сессия, здесь `tomorrow`, регистрирует весь экземпляр снова.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
mkdir -p robotics/обзоры robotics/заметки robotics/build robotics/статьи
printf '# Обзор DDS\n\nDDS без брокера, см. [замеры]''(../заметки/Замеры.md).\n' > "robotics/обзоры/Обзор DDS.md"
printf '# Обзор Zenoh\n\nZenoh, см. [старое]''(Старое.md).\n' > "robotics/обзоры/Обзор Zenoh.md"
printf '# Замеры\n\n3 мс.\n' > robotics/заметки/Замеры.md
printf 'xx\n' > robotics/build/out.txt
printf 'log\n' > robotics/run.log
printf '# Робототехника\n' > robotics/README.md
flowkit connect core robotics --description "Робототехника"
flowkit ignore robotics --add "build/**" "*.log"
flowkit register robotics .
for n in $(seq 1 25); do printf '# Статья %s\n' "$n" > "robotics/статьи/Статья $n.md"; done
printf '# Сводка\n\nСм. [обзор]''(../обзоры/Обзор%%20DDS.md).\n' > "robotics/статьи/Сводка.md"
flowkit register robotics статьи
-->

<!-- run -->
```sh
echo "Проверено на CycloneDDS." >> "robotics/обзоры/Обзор DDS.md"
printf '# Новое\n' > robotics/обзоры/Новое.md
flowkit register robotics . --session tomorrow
```

<!-- output -->
```
instance: robotics
unchanged: 29
changed_outside:
  count: 1
  paths:
  - обзоры/Обзор DDS.md
  message: 'Not registered, because the text was already changed when you came to it. Show the owner the difference and ask: `accept robotics обзор-dds` keeps the text as it is now, `revert robotics обзор-dds` restores the registered text and drops every edit since, or leave it unregistered. If you made the change yourself, for example with a shell command, accept it.'
notes:
- status: new
  path: обзоры/Новое.md
  id: новое
  type: note
  edition: 1
```

Новый файл зарегистрирован, изменённая заметка — нет: решать о чужой правке [вам](decide-on-outside-edit.md). До тех пор карта хранит редакцию и контрольную сумму зарегистрированного текста. Если в той же сессии назвать этот файл прямо, тоже будет отказ `changed_outside`, вместе с разницей.

Если вместо правки встретился файл, который пропал или перестал читаться во время регистрации, ищите его в `skipped`. Восстановите файл или доступ и повторите регистрацию. [Поля ответа](../contracts/register-folders.md).

## Отсеянные файлы

Файл, который отсеивает карта или git, при прямом названии получает отказ `ignored_path`. `--force` всё равно его регистрирует, и дальше это обычная заметка.

Шаблон убирают командой `flowkit ignore robotics --remove "*.log"`. Добавление и удаление шаблонов не трогает зарегистрированные заметки: такой файл остаётся зарегистрированным, а ответ называет его в `still_registered`.
