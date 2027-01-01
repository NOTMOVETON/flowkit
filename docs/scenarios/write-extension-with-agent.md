# Как поручить агенту написать расширение?

Подключите встроенное расширение `authoring` и скажите агенту своими словами, что нужно. Оно ведёт агента через всю работу: разрезать практику на навыки, написать манифест и контракты, проверить результат. Установить `authoring` должен человек, дальше оно подключается как любое расширение.

## Подключить

Здесь проект уже есть, а `authoring` ещё не установлено.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
-->

<!-- run: fails -->
```sh
flowkit connect authoring authoring
```

<!-- output -->
```
error:
  code: extension_not_installed
  message: 'authoring is not installed. A person can run: flowkit install bundled:authoring.'
...
```

Человек устанавливает расширение, и подключение проходит:

<!-- run -->
```sh
flowkit install bundled:authoring
flowkit connect authoring authoring
```

<!-- output -->
```
Install this extension for all your projects and let agents run its operations as programs on this computer:
  extension: authoring@1.1.0
...
address: authoring
path: authoring
extension: authoring@1.1.0
...
```

## Что сказать агенту

- «Сделай расширение из того, как мы принимаем решения» — агент откроет `authoring.create`.
- «Перенеси эту папку с навыком во FlowKit» — агент откроет `authoring.port` ([как перенести навык](port-skill.md)).

Навыки `manifest`, `contracts`, `operations` и `testing` — это справочник формата, написанный для агентов. Новые расширения попадают в `extensions/<id>` проекта.

Цель достигнута, когда `flowkit validate extensions/<id>` отвечает `valid: true`, а вы открыли новый навык на настоящем вопросе и довольны тем, что он говорит агенту.

Чтобы воспользоваться `authoring` один раз и не подключать его, откройте `ext:authoring.create` ([метод на один раз](use-method-once.md)).

Для уже существующего расширения у `authoring` есть отдельный навык [разбора замечаний](feedback-fix.md).

Как написать расширение руками, показывает [самый маленький пример](write-smallest-extension.md).
