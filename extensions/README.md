# Как начать проект · FlowKit 0.8.0

Установите нужный пакет из исходного дерева или архива исходников. Все три независимы и опираются на `core@0.3.7`, который устанавливает `init`. В пакете находятся инструкции и описанные шаблоны, а не рабочие каталоги проектов.

| Пакет | Шаблон | Для чего |
|---|---|---|
| [code-process@0.7.0](code-process/README.md) | `development` | Начать с кода или документации, возвращаться к любой задаче |
| [wiki@0.7.0](wiki/README.md) | `space` | Объединить знания ветви вики |
| [research@0.7.0](research/README.md) | `laboratory` | Проверять источники и гипотезы |

## Один проект, разные поручения

Bash из корня репозитория, временный workspace:

```bash
W=$(mktemp -d)
fk() { flowkit --workspace "$W" "$@"; }
flowkit init "$W"
fk install extensions/code-process
fk project templates code-process@0.7.0
fk project create code-process@0.7.0 development atlas "$W/atlas" --language русский
fk register "$W/atlas"
fk session open atlas --context
fk skill brief atlas document
fk skill brief atlas implement
```

`project templates` показывает назначение и заполнение файлов. `project create` подставляет ID, создаёт декларацию, авторские файлы и пустые карту, дерево работ и планы. До регистрации реального проекта уточните его границы в `project.md` и настройки в `implement.md`. Занятые файлы не заменяются. Регистрация делается один раз, не при смене поручения.

«Опиши поведение карточки» не разрешает менять код. «Исправь проверку ISBN» не требует до этого составить справочник. Позже можно вернуться к справочнику. Чтобы поручить отдельный шаг только архитектору, см. [связь с лабораторией](../examples/architecture/README.md) и [RSVP](../examples/rsvp/README.md).

Установка пакета не переключает действующие экземпляры, не переводит заметки между типами и не объединяет графы. Для существующих проектов используйте [предпросмотр обновления](../process/knowledge/contracts/technical/19-workspace-upgrade.md), не `project create`.
