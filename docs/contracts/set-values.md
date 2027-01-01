# Как flowkit set читает значение: где текст, а где число или список?

**Значение — это текст в том виде, в каком его набрали.** Как YAML оно читается, только если это видно с виду: `true`, `false`, `null`, число, начало `[` или `{` и кавычки вокруг всего значения. Всё остальное остаётся текстом.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit connect core robotics/arm --description "Роборука"
flowkit set robotics.arm works.noise title="Почему шумит энкодер" now="Собираю измерения"
-->

```mermaid
flowchart LR
    a{"Пусто или одни пробелы?"} -->|"да"| clear["Поле очищается"]
    a -->|"нет"| b{"Похоже на YAML с виду?"}
    b -->|"нет"| text["Обычный текст"]
    b -->|"да"| c{"Это верный YAML?"}
    c -->|"да"| yaml["Значение YAML"]
    c -->|"нет"| err["Отказ invalid_yaml"]
```

«Похоже на YAML с виду» — это первые четыре строки таблицы: слова `true`, `false`, `null`, число, скобка в начале, кавычки вокруг всего.

| Значение | Пример | Что сохранится |
|---|---|---|
| `true`, `false` или `null` | `urgent=true` | Логическое значение; `null` очищает |
| Число | `limits.current=2.5` | Число |
| Начинается с `[` или `{` | `after=[wiring, firmware]` | Список или объект |
| В кавычках целиком | `now='"42"'` | Текст между кавычками |
| Пусто или пробелы | `question=` | Поле очищено |

Всё прочее — текст, даже там, где YAML увидел бы другое: `007`, `~`, `Yes`, `2027-01-05`, `- пункт`, `ток: 2.5`, `` `code` first ``. Так что прозу можно писать не задумываясь, кроме двух случаев ниже.

## Текст, похожий на список

<!-- run: fails -->
```sh
flowkit set robotics.arm works.noise now='[черновик] проверить фильтр'
```

<!-- output -->
```
error:
  code: invalid_yaml
  message: "The value of now begins like a list, a mapping or quoted text but is not valid YAML. If it is plain text, put all of it in quotes. Invalid YAML: expected '<document start>', but found '<scalar>'\n  in \"<unicode string>\", line 1, column 12:\n    [черновик] проверить фильтр\n               ^"
  details:
    field: now
```

Значение начинается как список, но им не является. FlowKit не выбирает за вас: любая догадка иногда сохранила бы не то. Кавычки внутри значения делают его текстом, а для оболочки нужны свои кавычки вокруг них:

<!-- run -->
```sh
flowkit set robotics.arm works.noise now='"[черновик] проверить фильтр"'
```

<!-- output -->
```
instance: robotics.arm
target: works.noise
status: changed
fields:
  now: '[черновик] проверить фильтр'
```

## Число там, где нужен текст

Это тоже отказ, и выход тот же — кавычки:

<!-- run: fails -->
```sh
flowkit set robotics.arm works.noise now=42
```

<!-- output -->
```
error:
  code: invalid_value
  message: Expected text in now. Put text that reads as a number, true, false or null in quotes.
  details:
    field: now
```

У записи и документа типы задаёт контракт расширения, и тогда отказ приходит от него (`schema_validation`).

Агент, вызывающий команду как инструмент, передаёт те же строки, только без кавычек оболочки.
