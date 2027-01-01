# Как добавить правило для всех экземпляров расширения?

Попросите агента записать правило пользователя командой `flowkit extension-rules`. Оно появится у всех ваших экземпляров этого расширения на машине и в разовых вызовах. Правило для одной папки по-прежнему пишется в её `instance.yaml`.

Начинаем с двух экземпляров `reading-list`: `robotics` и `history`. В обоих нужна ссылка на страницу для каждой цитаты. В `robotics` уже есть своё правило о единицах измерения.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list robotics
flowkit connect reading-list history
printf 'rules: Указывай единицы измерения.\n' >> robotics/instance.yaml
-->

## Запишите правило

Если это поправка из [замечания](../concepts/feedback.md), согласуйте точную формулировку с владельцем. Здесь она подходит любому навыку расширения.

<!-- run -->
```sh
flowkit extension-rules reading-list --add 'Указывай страницу для каждой цитаты.'
```

<!-- output -->
```
extension: reading-list@1.0.0
...
rules: Указывай страницу для каждой цитаты.
```

Команда показывает и путь `file` к пользовательскому YAML. Для добавки только к навыку чтения укажите `--skill read`.

## Проверьте два экземпляра

<!-- run -->
```sh
flowkit --session robotics open robotics | grep -E '^## (User rules|Rules of)|^Указывай'
flowkit --session history open history | grep -E '^## (User rules|Rules of)|^Указывай'
```

<!-- output -->
```
## User rules for `reading-list`
Указывай страницу для каждой цитаты.
## Rules of `robotics`
Указывай единицы измерения.
## User rules for `reading-list`
Указывай страницу для каждой цитаты.
```

Общее правило видно при обоих входах. В `robotics` ниже есть правило экземпляра, а в `history` — только общее. Если два правила расходятся, действует местное.

<!-- run -->
```sh
flowkit extension-rules reading-list --skill read --add 'Сначала дай ответ на вопрос.'
```

<!-- output -->
```
extension: reading-list@1.0.0
...
rules: Указывай страницу для каждой цитаты.
skills:
  read:
    add: Сначала дай ответ на вопрос.
```

Команда показывает добавку к `read` вместе с введённым ранее общим правилом. Если имя навыка изменилось в новой версии, команда подскажет выбрать имя из объявленных.

<!-- run: fails -->
```sh
flowkit extension-rules reading-list --skill summarize --add 'Сначала дай ответ на вопрос.'
```

<!-- output -->
```
error:
  code: unknown_skill
...
```

Выберите навык из `details.known` и повторите команду. Прежние правила остались на месте.

Если правило нужно сохранить только для `robotics`, перенесите его в `rules` этого экземпляра и уберите из пользовательского файла. Как ограничить правило конкретным экземпляром, показывает [сценарий изменения экземпляра](adjust-instance.md). Путь, форма YAML и проверка указаны в [контракте](../contracts/extension-rules.md).
