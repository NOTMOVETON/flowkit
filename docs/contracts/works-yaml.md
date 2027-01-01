# Что записано в works.yaml и в архиве работ?

`state/works.yaml` хранит живые работы экземпляра, `archive/works.yaml` — закрытые, оба в одной форме: `format: 1` и объект `works` из имени работы в её поля. У живой работы статус `open`, `active` или `paused`, у закрытой `done` или `cancelled`. Порядок в живом файле — очередь. Оба лежат в папке экземпляра, если [`instance.yaml`](instance-paths.md) не называет других мест, и оба идут в git.

Пишут их команды [`set`, `move`, `reopen`](../reference/commands/state.md), [`open --work`](../reference/commands/context.md#open) и операции расширения своим ответом. Файлы появляются с первой записью. Отсутствующий или пустой файл значит, что работ нет. Как поля влияют друг на друга, сказано в [правилах работ](works.md); здесь только содержимое файлов.

## Пример целиком

У расширения `planning` из примера есть часть `works` с одним своим полем `estimate`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
mkdir -p extensions/planning robotics/arm/решения
cat > extensions/planning/extension.yaml <<'Y'
format: 2
id: planning
version: 1.0.0
description: Plan works with their size
skills:
  plan: {description: Split a goal into works, instructions: [core.frame]}
state:
  works: {include: core.works, fields: {estimate: Hours of work}}
Y
flowkit connect core robotics
flowkit connect ./extensions/planning robotics/arm --name manipulator
echo "# Бюджет задержки" > "robotics/arm/решения/Бюджет задержки.md"
flowkit register robotics.manipulator "решения/Бюджет задержки.md"
-->
<!-- run -->
```sh
flowkit set robotics.manipulator works.контур title="Контур управления за 10 мс"
flowkit set robotics.manipulator works.часы title="Проверить часы" parent=контур materials+=бюджет-задержки
flowkit set robotics.manipulator works.часы status=done outcome="Часы монотонны"
flowkit set robotics.manipulator works.расчёт title="Расчёт задержки" parent=контур after=[часы] status=active \
  urgent=true estimate=6 question="Укладываемся ли в 10 мс?" open+="Какой худший случай?" \
  now="Сравниваю две оценки" materials+=бюджет-задержки
cat robotics/arm/state/works.yaml
```
<!-- output -->
```yaml
...
format: 1
works:
  контур:
    title: Контур управления за 10 мс
    status: open
    done:
      часы: Часы монотонны
    updated: '2026-12-31'
  расчёт:
    title: Расчёт задержки
    parent: контур
    after:
    - часы
    status: active
    urgent: true
    question: Укладываемся ли в 10 мс?
    open:
    - Какой худший случай?
    now: Сравниваю две оценки
    materials:
    - бюджет-задержки
    updated: '2026-12-31'
    estimate: 6
```
<!-- run -->
```sh
cat robotics/arm/archive/works.yaml
```
<!-- output -->
```yaml
format: 1
works:
  часы:
    title: Проверить часы
    parent: контур
    status: done
    materials:
    - бюджет-задержки@1
    outcome: Часы монотонны
    updated: '2026-12-31'
    closed: '2026-12-31'
```

Закрытая работа называет материал с редакцией `@1`, живая — без: живая идёт за заметкой, закрытая говорит, по какому тексту решили.

## Поля работы

| Поле | Значение | Кто заполняет | Смысл |
|---|---|---|---|
| `title` | текст в одну строку, обязательно | вы | Что это за работа |
| `parent` | имя работы | вы | Работа, в которую она входит |
| `after` | список имён работ | вы | Что должно закрыться, прежде чем её начинать |
| `status` | `open`, `active`, `paused`, `done`, `cancelled`; обязательно | вы; у новой `open` | Где она сейчас. `done` и `cancelled` закрывают |
| `urgent` | `true` | вы | Место в очереди не меняет. Вводный текст проекта ставит такую идущую работу первой, а сессиям, узнающим о ней, велят заняться ею сразу |
| `skill` | текст: имя навыка без адреса | `open --work` или вы | Последний навык, открытый для работы |
| `question` | текст | вы | Что надо выяснить |
| `open` | список текстов | вы | Оставшиеся вопросы |
| `now` | текст | вы | Что происходит сейчас |
| `materials` | список [ссылок](note-references.md) | вы | Заметки, на которые опирается работа |
| `outcome` | текст | вы | Что получилось; для `done` обязательно. У отменённой — причина |
| `done` | объект: имя работы в строку | FlowKit | Итог каждой закрытой дочерней; для отменённой `cancelled` и причина |
| `updated` | дата | FlowKit | День последнего изменения |
| `closed` | дата | FlowKit | День закрытия; только в архиве |
| любое другое | любое | вы | Поля, объявленные расширением в `fields` его [`extension.yaml`](extension-types-and-state.md) |

Поля, которые заполняет FlowKit, командой задать нельзя:

<!-- run: fails -->
```sh
flowkit set robotics.manipulator works.расчёт closed=2026-12-30
```
<!-- output -->
```
error:
  code: system_input
  message: FlowKit fills closed; do not set it.
  details:
    fields:
    - closed
```

Поля пишутся в порядке таблицы. Пустые значения не пишутся: отсутствующий список — пустой, а `urgent: false` — то же, что отсутствие `urgent`. Даты — день в часовом поясе машины, `YYYY-MM-DD` в кавычках.

Имя работы начинается с буквы любого алфавита или цифры и продолжается буквами, цифрами, `_` и `-`. Оно уникально среди живых и архивных, так что новая работа не может взять имя закрытой.

## Два файла, один список

Имена в `parent`, `after` и `done` могут вести в другой файл: выше `расчёт` ждёт `часы`, а те уже в архиве. Прежде чем счесть имя ошибочным, загляните туда.

Закрытие переносит запись из одного файла в другой, `reopen` возвращает её в конец очереди и убирает редакции из `materials` ([закрытие и возврат](work-closing.md)). Если работа из-за сбоя оказалась в обоих файлах, она считается живой.

Порядок в `state/works.yaml` значим: работы делают сверху, а `move` меняет порядок. В `archive/works.yaml` они стоят в порядке закрытия.

## Что проверяется при чтении

Файл, нарушающий форму, даёт `invalid_state` с путём и причиной любой команде, работающей с этой частью, пока его не исправят. Отклоняется:

| Ошибка | Пример |
|---|---|
| `format` не равен числу 1, или рядом с `format` и `works` есть другое поле | `format: 2` |
| Запись без `title` или `status`, заголовок в несколько строк | |
| Статус, которому место в другом файле | `status: done` в состоянии |
| Поле, которого нет ни у FlowKit, ни у расширения, в живом файле | `priority: high` |
| Значение не того вида; тексту, похожему на число или логическое значение, нужны кавычки | `question: 42` |
| В `after` не имя работы, в `materials` не ссылка | `after: [a.b]` |
| Невалидный YAML; у `reason` тогда код `invalid_yaml` | ключ, стоящий дважды |

<!-- run: fails -->
```sh
sed -i 's/status: active/status: done/' robotics/arm/state/works.yaml
flowkit state robotics.manipulator works
```
<!-- output -->
```
error:
  code: invalid_state
  message: '/home/you/wiki/robotics/arm/state/works.yaml: work расчёт cannot have the status done here.'
  details:
    path: /home/you/wiki/robotics/arm/state/works.yaml
    reason:
      code: invalid_value
      message: work расчёт cannot have the status done here.
      details:
        field: work расчёт
```

Повтор элемента в списке не отклоняется, хотя `set` так не пишет. Архив принимает ещё одно: поля, которых расширение не объявляет. Новая версия может убрать поле, а закрытые работы сохраняют то, что в них было, пока их не вернёт [`reopen`](work-closing.md#возврат). Что происходит с проектом, пока файл повреждён, сказано в [повреждённом состоянии](state-damage.md).

## Связи между работами чтение не проверяет

Несуществующий `parent`, две работы, ждущие друг друга, или материал, чьей заметки нет, файл нечитаемым не делают. Команды такое писать отказываются: `unknown_work`, `work_cycle` или код ссылки. После правки руками или [слияния веток](merging.md) спросите [`flowkit problems`](problems.md):

- `unknown_works` называет имена в `parent` и `after`, которых нет ни у одной работы. Такое имя в `after` не даёт начать: `set … status=active` отвечает `blocked` со статусом `unknown`. Работа с таким `parent` стоит при входе в экземпляр на верхнем уровне;
- `work_circles` называет работы, ждущие друг друга. Ставшие родителями друг друга перечислены при входе одна под другой, начиная с первой в файле;
- `dead_materials` называет материалы, не ведущие к заметке.
