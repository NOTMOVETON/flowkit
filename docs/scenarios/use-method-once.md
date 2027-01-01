# Как воспользоваться расширением, не подключая его?

Любое установленное расширение можно вызвать разово: открыть `ext:<extension>.<skill>` и в `--from` назвать экземпляр, в котором вы работаете. Навык получает настройки расширения по умолчанию, а правила и места для заметок — от вызывающего экземпляра. Результат остаётся там, где вы работаете. Подключайте расширение, только когда нужно, чтобы оно что-то хранило.

Действует здесь агент. Вы просите его, например, разобрать одну спецификацию так, как это делает список чтения. Пример расширения `reading-list` установлен, а подключён только `core`: к `robotics` и `robotics/arm`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Манипулятор: прошивка и расчёты"
printf 'instructions: Пиши заметки по-русски.\n' >> flowkit.yaml
printf 'rules: Указывай единицы измерения.\n' >> robotics/arm/instance.yaml
mkdir robotics/arm/reviews
flowkit describe robotics.arm reviews --about "Итоги чтения"
-->

## Найдите, что есть

Вводный текст экземпляра перечисляет установленные расширения, которые можно из него вызвать:

<!-- run -->
```sh
flowkit open robotics.arm | sed -n '/^## Other extensions/,$p'
```

<!-- output -->
```
## Other extensions

Open `ext:<extension>.<skill>` for a single call without an instance, with from `robotics.arm` when it is about this one.

- `ext:reading-list` — Keep a queue of things to read and turn each into a short summary — skills: frame, read, initialize
```

## Вызовите навык

<!-- run -->
```sh
flowkit open ext:reading-list.read --from robotics.arm --inputs '{source: "https://www.omg.org/spec/DDS/", question: "От чего зависит задержка?"}'
```

<!-- output -->
```
# ext:reading-list.read

Read one source for a question and keep a summary of it

## Brief

From the caller:
...
source: https://www.omg.org/spec/DDS/
question: От чего зависит задержка?
...
mode: human
...
length: normal
...
```

В этом же ответе агент видит, где сохранять заметки и по каким правилам. Посмотрим только эти строки.

<!-- run -->
```sh
flowkit --session another open ext:reading-list.read --from robotics.arm --inputs '{source: "https://www.omg.org/spec/DDS/"}' \
  | grep -E '^## The project of the caller|^Instance:|Итоги чтения|^Пиши заметки по-русски|^Указывай единицы измерения'
```

<!-- output -->
```
Пиши заметки по-русски.
## The project of the caller
Instance: `robotics.arm`
- `reviews/` — Итоги чтения
Указывай единицы измерения.
```

После постановки идут контракты и инструкции. Поле `folder` в постановке отсутствует даже с `--from`. Значит, агент читает источник из `source` и пропускает очередь. Подойдут ссылка, путь к файлу или заметка. Если вы попросили «прочитай следующее», агент попросит назвать источник.

Цель достигнута, когда агент вернул конспект в `summary_text` и короткий ответ в `answer`, а `flowkit status` перечисляет те же экземпляры, что и раньше. Если по правилам проекта конспект нужно сохранить, агент пользуется папками, типами заметок и шаблонами `robotics.arm`. `flowkit brief ext:reading-list.read` показывает контракт результата.

Чтобы изменить настройку на один этот вызов, передайте её в постановке: `--inputs '{source: ..., length: short}'`.

## Чего нет без экземпляра

| Нет | Что происходит |
|---|---|
| Состояния | Очередь бывает только у подключённого экземпляра. Агент пропускает `next`, даже если раздел операции есть в ответе `open` |
| Работ | `--work` отклоняется |
| Папки и карты | Для расширения ничего не создаётся и не регистрируется |
| Правил экземпляра цели | Применяются пользовательские правила расширения и правила [вызывающего экземпляра](../contracts/caller-context.md) |
| Настроек | Действуют значения расширения по умолчанию, если постановка не задаёт другие |

Поэтому делу на несколько сессий или очереди из ждущих записей нужен [подключённый экземпляр](connect-extension.md).

## Если дело оказалось долгим

Вы просите вести чтение как работу, и агент добавляет к вызову `--work`. Отказ приходит раньше, чем агент получит какой-либо текст:

<!-- run: fails -->
```sh
flowkit open ext:reading-list.read --from robotics.arm --work чтение --inputs '{source: "https://www.omg.org/spec/DDS/"}'
```

<!-- output -->
```
error:
  code: invalid_request
  message: A single call without an instance has no works.
...
```

Работу всё равно может вести тот экземпляр, в котором вы находитесь: создайте её там командой [`set`](carry-work.md) и откройте навык без `--work`. Чтение можно и [отдать субагенту](hand-work-to-subagent.md): поручение на `ext:reading-list.read` создать можно.

## Когда вызов запрещён

Экземпляр сам говорит, какими другими расширениями он пользуется. Если в `instance.yaml` у `robotics.arm` стоит `extensions: none`, раздела выше во вводном тексте нет, а вызов с `--from robotics.arm` отклоняется:

<!-- run: fails -->
```sh
printf 'format: 1\nextension: core\ndescription: Манипулятор\nextensions: none\n' > robotics/arm/instance.yaml
flowkit open ext:reading-list.read --from robotics.arm --inputs '{source: x}'
```

<!-- output -->
```
error:
  code: not_visible
  message: 'ext:reading-list.read cannot be used from robotics.arm: its instance file does not make reading-list visible.'
...
```

Отказ ничего не меняет. Изменить список может решить только владелец ([как это сделать](adjust-instance.md), [что охватывает видимость](../contracts/visibility.md)). Без `--from` тот же вызов проходит, потому что обзор из себя ограничивает только экземпляр. Агент, который работает для `robotics.arm`, оставляет `--from`.

Постановка без обязательного поля отклоняется с `schema_validation`, где поле названо. Расширению с кодом нужно разрешение на этот код, прежде чем заработают операции, — так же, как в экземпляре.
