# Что возвращает `flowkit search`?

`flowkit search <instance> <query>` возвращает зарегистрированные заметки экземпляра, которые лучше всего отвечают на запрос. У каждой находки есть ссылка, путь, кусок точного текста и связанные с ней заметки. Поиск по словам работает всегда. Смысловой поиск работает, когда настроена [модель](search-models.md); если нет, ответ говорит об этом в `unavailable` и всё равно остаётся ответом.

Где ищет команда и как сузить выдачу, описано в [области поиска](search-area.md). Несколько формулировок, ссылки и `--careful` — в [расширенном поиске](search-extras.md). Как строится порядок находок, объясняет [устройство поиска](../architecture/search-ranking.md). Полагаться можно на то, что сказано здесь, а не на порядок двух похожих находок.

## Вопрос и ответ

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

<!-- run -->
```sh
flowkit search robotics "ограничен ток мотора"
```

<!-- output -->
```
instance: robotics
searched:
- robotics
results:
- ref: power
  edition: 1
  path: robotics/motors/power.md
  type: note
  fragment: Ток мотора ограничен 3 А.
  heading: Питание мотора
  found_by:
  - lexical
  distance: 0
  via: []
  links:
  - relation: about
    to: sensor
...
truncated: false
methods:
- lexical
unavailable:
- method: semantic
  code: semantic_off
  message: Semantic search is switched off in the settings.
  enable: flowkit config search.semantic local
```

## Поля ответа

| Поле | Значение |
|---|---|
| `instance` | Экземпляр, от имени которого ищут; без него поля нет |
| `searched` | Адреса, в которых искали, по алфавиту |
| `results` | Находки, лучшие первыми |
| `truncated` | `true`, если находок больше, чем пропустил `--limit` |
| `methods` | Сработавшие способы: `lexical` по словам, `semantic` по смыслу |
| `unavailable` | Несработавшие способы: `code`, `message` и, если поможет команда, `enable`. Нет поля — сработали все |
| `careful` | Только с `--careful`: какая модель читала, сколько находок, сколько секунд |
| `waiting` | Куски заметок, которые смысловой поиск [ещё не знает](search-index.md): число и команда, которая доделает |
| `unreadable` | Экземпляры, в которых искать не удалось, с причиной |
| `search_hint` | Один раз на машине, когда [сменилась модель по умолчанию](search-model-choice.md) |

## Поля находки

| Поле | Значение |
|---|---|
| `ref` | [Ссылка](note-references.md), как её пишет действующий экземпляр: `power` для своей заметки, `robotics.arm:grip` для чужой. Её можно как есть передать в `read`, `link` или постановку |
| `edition` | Зарегистрированная редакция, к которой относится текст; `null` у закрытой работы |
| `path` | Путь от корня проекта |
| `type` | Тип заметки, у закрытой работы `work` |
| `fragment` | Не больше 280 знаков точного текста вокруг большинства искомых слов, `…` там, где отрезано. Если слов в тексте нет — `about` или заголовок |
| `heading` | Заголовки над этим местом через ` > `, например `Копии > Хранение`. Короткие разделы ищутся одним куском, поэтому само место может быть ниже по фрагменту |
| `found_by` | `lexical`, `semantic` или `link` — заметка здесь только из-за своих ссылок |
| `formulations` | [Какие формулировки](search-extras.md) её нашли |
| `distance`, `via` | 0 и пусто у прямой находки; с `--depth` число ссылок от ближайшей находки и путь туда |
| `links`, `more_links` | [Связанные заметки](search-extras.md) |

Фрагмент нужен, чтобы решить, что читать. Он не заменяет заметку: `flowkit read` даёт путь и состояние файла. Оценки не возвращаются, потому что вне одного ответа они ничего не значат.

## Пустой ответ

Отсутствие находок — не ошибка: `results` пуст, код выхода 0.

<!-- run -->
```sh
flowkit search robotics "пингвины" | head -6
```

<!-- output -->
```
instance: robotics
searched:
- robotics
results: []
truncated: false
methods:
```

Для поиска по словам это значит, что ни в одном тексте нет ни одного из слов. Регистр, `ё` или `е` и грамматическая форма русского или английского слова не важны. Служебные слова вроде `и` или `the` считаются, только если других в вопросе нет. Смысловой поиск почти всегда что-то находит, поэтому ответ с находками ещё не доказывает, что вики знает тему.

## Пределы

| Что | Предел |
|---|---|
| Находки | 20, с `--limit` от 1 до 100 |
| Кандидаты на каждый способ и формулировку | 50, или на один больше `--limit`, если это больше |
| Дополнительные формулировки | 5 |
| Фрагмент | 280 знаков |

`--offset` нет. Когда `truncated` равно `true`, точный вопрос поможет лучше длинного списка.

## Отказы и неполные ответы

| Код | Когда |
|---|---|
| `unknown_instance`, `broken_instance` | Действующий экземпляр или названный в `--in` или `--tree` не существует или отключён |
| `not_visible` | `--in` называет экземпляр, невидимый для действующего |
| `invalid_request` | Больше одного из `--in`, `--tree`, `--project` |
| `invalid_path` | `--folder` выходит за пределы экземпляра |
| `schema_validation` | Число вне диапазона, больше пяти `--also`, пустой запрос |
| `project_not_approved` | Проект не разрешён на этой машине |

Всё остальное не отказ, а более скромный ответ: нет модели, молчит внешний сервис, у экземпляра повреждена карта. **Ответ без `unavailable`, `waiting` и `unreadable` полон**; с одним из них «ничего не найдено» значит меньше. Поиск ничего не меняет в проекте, кроме своего индекса, и повторять его можно когда угодно.

## Как заметить нарушение

Возьмите слово из одной зарегистрированной заметки и ищите его в её экземпляре: заметка должна быть среди находок, если `truncated` не `true`. Любой `fragment` без своих `…` должен стоять в зарегистрированном тексте, в `about` или в заголовке. Ни одна находка и ни одна ссылка не должны вести в экземпляр, скрытый от действующего. Если в ответе нет какого-то способа, он должен быть назван в `unavailable`.
