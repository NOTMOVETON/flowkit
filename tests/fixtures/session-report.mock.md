# Итог сессии · макет

Пример будущего отчёта. В подготовленном срезе выбрано ревью человека (`review_required: true`).

```text
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Сессия 756856a24ecd439890542dfc5b4263d5 (alpha) ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
├── flowkit session open alpha --context
├── flowkit work create alpha --title "Записать метку BLUE" --situation "Срез подготовлен, требуется ревью человека" → w1
├── flowkit work start alpha w1 --note "Записываем метку и проверяем результат"
├── flowkit skill instructions alpha create-marker.marker
├── flowkit work create alpha --parent w1 --title "Проверить содержимое файла" --situation "Проверяющему переданы путь и ожидаемая метка" → w2
│       ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
│   ┕━━━┫ Сессия 6f8f72f97d84422681fe9e734a8c12a4 (alpha) ┃
│       ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
│       ├── flowkit session open alpha
│       ├── flowkit work show alpha w2
│       ├── flowkit work start alpha w2 --note "Организуем независимое чтение"
│       ├── flowkit skill instructions alpha create-marker.marker.inspect.check
│       ├── flowkit skill brief alpha create-marker.marker.inspect.check.compare
│       │       ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
│       │   ┕━━━┫ Сессия 002b07b6b72340d59e65e79de0bdaf40 (alpha) ┃
│       │       ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
│       │       ├── flowkit session open alpha
│       │       ├── flowkit work show alpha w2
│       │       └── flowkit skill instructions alpha create-marker.marker.inspect.check.compare
│       └── flowkit close w2 --note "Прочитаны четыре байта BLUE, значение совпало"
├── flowkit work update alpha w1 --revision 2 --situation "Проверка пройдена. Ждём ревью человека"
└── flowkit work list alpha
```

К концу сессии `w1` — в работе, `w2` — выполнено. После ревью агент сможет завершить `w1` командой `flowkit close w1 --note "Срез принят"`. При выборе `review_required: false` агент может завершить срез сразу после проверки. Последующие правки оформляются отдельной работой.
