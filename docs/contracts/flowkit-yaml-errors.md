# Что FlowKit не принимает в flowkit.yaml?

Ошибка в `flowkit.yaml` останавливает все команды, которым нужен проект. FlowKit называет первую найденную ошибку, а команда ничего не меняет. Исправьте файл руками и повторите команду.

Что может стоять в файле, описано в [обзоре flowkit.yaml](flowkit-yaml.md).

## Отказы

| Ошибка | Код |
|---|---|
| `format` отсутствует или не равен числу 2 | `invalid_project` |
| Неизвестное поле, в том числе внутри объявления расширения, элемента `instances` или `instructions`; нет `version` или `path` | `invalid_fields` |
| `core` в `extensions`; одна папка дважды (`a` и `a/` — одна и та же); два экземпляра с одним адресом | `invalid_project` |
| `version` не `X.Y.Z` | `invalid_version` |
| Идентификатор расширения или имя экземпляра против правила имён, в том числе папка вроде `my notes` без `name` | `invalid_name` |
| Папка экземпляра абсолютная, содержит `..` или имеет в пути `.git`, `.flowkit` или `.secrets` | `invalid_path` |
| Пустые `description`, `instructions`, `source`, `digest` или `path`; список или объект не там, где нужны | `invalid_value` |
| Всё, чего нет в [таблице раздела `search`](flowkit-yaml.md#search) | `schema_validation` |
| `flowkit.yaml` — символическая ссылка, или у него есть вторая жёсткая ссылка | `invalid_project` |

Правило имён есть в [заметке о том, что принимается в YAML](yaml-dialect.md#имена).

## Подсказка для неподходящего имени

Если имя не годится, ошибка предлагает то, что подошло бы:

<!-- setup
mkdir ~/wiki && cd ~/wiki && flowkit init
-->
<!-- file: flowkit.yaml -->
```yaml
format: 2
instances:
  - robotics
  - мои заметки
```
<!-- run: fails -->
```sh
flowkit status
```
<!-- output -->
```
error:
  code: invalid_name
  message: Use letters, digits, '_' and '-' for name of instance мои заметки (choose one with name:), not 'мои заметки'; 'мои-заметки' would do.
  details:
    field: name of instance мои заметки (choose one with name:)
    suggestion: мои-заметки
```

Правильно написать `- {path: мои заметки, name: заметки}`: папка сохраняет своё имя, а в адресе стоит другое.

## Проект пытается разрешить то, что разрешает только пользователь

<!-- file: flowkit.yaml -->
```yaml
format: 2
search: {external: true}
```
<!-- run: fails -->
```sh
flowkit status
```
<!-- output -->
```
error:
  code: schema_validation
  message: 'search/external: False was expected'
  details:
    label: search
    pointer: /external
    constraint: const
```
