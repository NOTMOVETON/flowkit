# Где ищет `flowkit search` и как сузить выдачу?

По умолчанию поиск идёт в одном названном экземпляре, без вложенных в него. Шире он становится только по просьбе: `--in`, `--tree` или `--project`, и только среди экземпляров, [видимых](visibility.md) от действующего. Почему так, объясняет [решение об области поиска](../decisions/search-scope.md). Ищется только зарегистрированный текст текущих редакций; сам ответ описан в [контракте поиска](search.md).

## Где ищут

| Вызов | Где |
|---|---|
| `search <instance> <query>` | Этот экземпляр, без вложенных |
| `… --in <address>` | Один другой экземпляр |
| `… --tree <address>` | Экземпляр и все в его папке на любой глубине |
| `… --project` | Все экземпляры, видимые действующему |
| `search <query>` | Весь проект без действующего экземпляра: ничего не скрыто, у каждой ссылки есть адрес |

В командной строке одно слово считается запросом. Вопрос из нескольких слов нужно брать в кавычки, иначе первое слово примут за экземпляр.

`--in` с невидимым экземпляром получает отказ `not_visible`. `--tree` и `--project` такие экземпляры пропускают молча; если это важно, сравните `searched`. Из трёх ключей можно дать только один:

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Рука"
mkdir robotics/motors
printf '# Датчик тока\n\nINA228 измеряет ток шунта.\n\n## Задержка\n\nПоказания запаздывают на 5 мс.\n' > robotics/sensor.md
printf '# Питание мотора\n\nТок мотора ограничен 3 А.\n' > robotics/motors/power.md
printf '# Захват\n\nСила захвата считается по току мотора.\n' > robotics/arm/grip.md
flowkit register robotics sensor.md motors/power.md
flowkit describe robotics power --about "Ограничения по току"
flowkit describe robotics sensor --about "Как меряется ток"
flowkit register robotics.arm grip.md --about "Как узнать силу захвата"
flowkit link robotics.arm grip based_on robotics:sensor
flowkit link robotics power about sensor
flowkit set robotics works.shunt title="Выбрать шунт" status=active
flowkit set robotics works.shunt status=done outcome="Взят шунт 2 мОм"
-->

<!-- run: fails -->
```sh
flowkit search robotics "ток" --in robotics.arm --project
```

<!-- output -->
```
error:
  code: invalid_request
  message: Choose one of in, tree and project.
  details: {}
```

## Как сузить находки

`--type` и `--folder` ограничивают находки, и каждый можно дать несколько раз. Папка считается от экземпляров, в которых ищут, вместе с подпапками. Тип можно писать вместе с расширением. Неизвестный тип или папка не получают отказа, а просто ничего не находят.

## Что вообще ищется

Ищется зарегистрированный текст. Правка, которую никто не зарегистрировал, ещё не находится, удалённая заметка уже не находится, а файл, который не заметка, не находится никогда. Заметки больше 4 MiB и файлы не в UTF-8 [в индекс не попадают](search-index.md).

## Старые редакции и закрытые работы

Поиск знает только зарегистрированный текст текущей редакции. Текст [старой редакции](editions.md) не ищется никогда, и с `--archive` тоже.

`--archive` добавляет работы, которые сделаны или отменены. У них ссылка `works.<name>` и тип `work`:

<!-- run -->
```sh
flowkit search robotics "шунт" --archive | sed -n '/^results/,/type/p'
```

<!-- output -->
```
results:
- ref: works.shunt
  edition: null
  path: robotics/archive/works.yaml
  type: work
```

Это не ссылка на заметку. Всю запись показывает `flowkit state robotics works.shunt`. Живые работы не ищутся: [они стоят во вводном тексте](instance-entry.md) своего экземпляра. Архив, который не читается, поиск не останавливает.
