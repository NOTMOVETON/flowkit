# Что агент получает, открыв навык?

`flowkit open <instance>.<skill> --inputs '{…}'` отдаёт один текст со всем, что нужно исполнителю: готовую постановку с источником каждого значения, контракты входа и результата, инструкции всех, кто вправе их давать, доступные навыки и операции и запись о работе, если она названа. Впереди идёт то из [вводных текстов проекта и экземпляра](entries.md), чего у сессии ещё нет. Сначала проверяется постановка: если она нарушает контракт, `open` отказывает и инструкций не даёт. Как это устроено, сказано в [заметке о постановке](skill-brief.md).

Заказчику, которому инструкции не нужны, хватит `flowkit brief <instance>.<skill>`: для чего навык, что он принимает и что возвращает.

## Порядок текста

```mermaid
flowchart TB
  entries["Вводные тексты, которых у сессии нет"] --> head["Адрес и описание навыка"]
  head --> brief["Постановка, контракты входа и результата"]
  brief --> instr["Инструкции по источникам"]
  instr --> extra["Навыки на вызов и операции"]
  extra --> work["Запись о работе, если есть --work"]
```

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit config search.semantic off
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect core robotics --description "Робототехника"
flowkit connect reading-list robotics/reading
printf 'skills: {read: {add: Числа всегда с единицами измерения.}}\n' >> robotics/reading/instance.yaml
printf '# Датчик тока\n\nПоказания запаздывают на 5 мс.\n' > robotics/sensor.md
flowkit register robotics sensor.md
flowkit set robotics.reading works.ina title="Прочитать про INA228"
flowkit open robotics.reading
-->

Вводные тексты у этой сессии уже есть, поэтому ответ начинается с навыка:

<!-- run -->
```sh
flowkit open robotics.reading.read --work ina \
  --inputs '{source: "Статья об INA228", question: "Какая задержка?", known: ["robotics:sensor"]}'
```

<!-- output -->
```
# robotics.reading.read

Read one source for a question and keep a summary of it

## Brief

From the caller:
...
source: Статья об INA228
question: Какая задержка?
known:
- robotics:sensor
...
Filled by FlowKit:
...
folder: /home/you/wiki/robotics/reading
mode: human
...
Default settings of the extension:
...
length: normal
...
## Inputs
...
Filled by FlowKit, do not pass: `folder`, `mode`.

## Outputs
...
A result may also have `brief` (the brief actually used), `assumptions` and `open_questions` (lists of texts).

## Instructions

When these texts disagree, the later one wins: the instructions of the extension, then those of the calling skill, then the user rules for the extension, then the rules of the instance and of its repository, then the instructions of the assignment.

### From the extension `reading-list`
...
# Read a source
...
### Rules of the instance `robotics.reading`

Числа всегда с единицами измерения.

## operation.next · `call robotics.reading next`
...
## Work `ina`
...
title: Прочитать про INA228
status: active
skill: read
...
Keep it current while you work: `set robotics.reading works.ina <field>=<value>`.
```

| Часть | Что в ней |
|---|---|
| Вводные тексты | Чего из вводных текстов проекта и экземпляра у сессии нет. Если есть оба, не выдаётся ничего, кроме разделов с изменившимся текстом |
| Адрес и описание | Адрес в том виде, в каком его вызвали; это может быть маршрут, например `code.discuss.research` |
| Brief | Все известные значения, сгруппированные по источнику ([подробнее](skill-brief.md)) |
| Inputs, Outputs | Оба [контракта](contract-files.md) как их написал автор, с комментариями. Ниже то, чего в тексте нет: какие поля заполняет FlowKit, какие сверх того требует маршрут, что поля `system` не идут в результат и какие три поля можно добавить к любому результату |
| Instructions | Одно предложение о приоритете, затем тексты по источникам: расширение, вызывающий навык, пользователь, экземпляр, поручение. Каждый источник назван заголовком; пустой пропускается |
| Маршруты | По каждому `use` навыка — сначала из расширения, затем [добавленные экземпляром](local-rules.md): адрес, описание, оба контракта и то, что расширение говорит заказчику. Инструкций того навыка здесь нет: их открывает тот, кто его выполняет |
| Операции | По каждой объявленной навыком: как [вызвать](operation-call.md), описание, оба контракта. Код не показан и не упоминается |
| Work | С `--work`: вся запись такой, какой она стала после этого вызова |

Маршрут, по которому пройти нельзя, не мешает открыть навык, который его предлагает. В его части стоит `Not available:` с причиной.

Части навыка выдаются при каждом открытии. Уже полученные общие правила и вводные тексты сессии не повторяются. К тому же части навыка неразделимы: при [бюджете](answer-size.md) он выдаётся целиком или никак.

## Чьи инструкции там стоят

- **Расширения:** тексты, объявленные навыком, с уже [заменёнными](local-rules.md) частями, если экземпляр их меняет.
- **Вызывающего навыка:** то, что маршрут добавляет в `instructions`, если к навыку пришли по маршруту. По старшинству он стоит [между расширением и экземпляром](local-rules.md).
- **Пользователя:** [общие правила и добавка к этому навыку](extension-rules.md).
- **Экземпляра:** `add` этого навыка из `instance.yaml`. Общие `rules` экземпляра и текст правил репозитория тоже входят в инструкции навыка, когда сессия ещё их не получала. Общий текст экземпляра стоит перед `add`. Разовый вызов от имени экземпляра получает [правила вызывающего](caller-context.md).
- **Поручения:** его собственные `instructions`, если навык открыт через поручение.

[Какой текст побеждает при споре и что экземпляр изменить не может](local-rules.md), сказано отдельно.

## С работой

`--work <name>` называет живую работу экземпляра, которому принадлежит навык. Её запись показывается, и в неё вносится открытие: `skill` получает имя навыка, а работа `open` становится `active`. Если предшествующая работа не сделана, это отклоняется с `blocked` ([порядок работ](work-order.md)). Сессия привязывается к работе и [узнаёт об изменениях в ней](carrying-work.md). Если бюджет не пропустил навык, работа не начата и не менялась.

Всё это происходит и без `--inputs`: кто хочет только посмотреть навык, не даёт `--work`. Разовый вызов через `ext:` отклоняет `--work` с `invalid_request`. `--from` передаёт контекст вызывающего экземпляра.

## `brief` для заказчика

<!-- run -->
```sh
flowkit brief robotics.reading.next
```

<!-- output -->
```
# robotics.reading.next

Return the item that is being read, or start the next waiting one, by priority and then in order

### Inputs

```yaml
# Nothing has to be passed.
properties: {}
```

`brief` принимает адрес навыка или, как здесь, операции. Для навыка он даёт описание, оба контракта и поля, которых вдобавок требует маршрут. Вводных текстов, значений, инструкций и операций в нём нет. Он ничего не пишет: работа не начинается, доставленным ничего не считается, в результате есть только поле `text`, без метки ответа. Агент пользуется им перед тем, как отдать дело другому. Адрес одного экземпляра отклоняется с `invalid_request`.

## Как заметить нарушение

Откройте навык и сравните с источниками: текст под «Inputs» — файл контракта, символ в символ; каждое значение постановки стоит ровно под одним источником; `flowkit state <instance> works.<name>` показывает ту же запись, что последняя часть. Нарушение — инструкции вместе с отказом, текст экземпляра выше текста расширения или инструкции вызываемого навыка в тексте вызывающего навыка.
