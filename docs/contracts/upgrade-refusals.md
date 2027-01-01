# Когда flowkit upgrade отказывается переходить?

Когда хоть один экземпляр расширения не может перейти на новую версию или сам вызов невозможен. Проект остаётся на прежней версии. Если команда успела установить новую версию, копия останется в хранилище. Как проходит успешный переход, описано в [заметке об upgrade](upgrading-extensions.md). Отдельно от проверки экземпляров сама запись может вернуть `file_error`. После исправления причины повторите команду. Если в ответе есть `details.paths`, сначала проверьте перечисленные файлы: откат их не восстановил.

## Экземпляр не подходит

Следующая версия расширения переименовала текст, который `books` заменяет. Замена перестала бы действовать, поэтому с такой версией экземпляр не загружается:

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
E=~/flowkit/examples/extensions/reading-list
flowkit install $E >/dev/null
flowkit connect reading-list books >/dev/null
printf 'format: 1\nextension: reading-list\nskills:\n  read:\n    replace:\n      summary_form: {text: "Три предложения: ответ, основание, чего не хватает."}\n' > books/instance.yaml
sed -i 's/summary_form/summary_shape/g; s/^version: 1.0.0/version: 2.0.0/' $E/extension.yaml
flowkit install $E >/dev/null
-->
<!-- run: fails -->
```sh
flowkit upgrade reading-list
```

<!-- output -->
```
error:
  code: upgrade_failed
  message: 'The project was not changed. books cannot move to reading-list@2.0.0: Skill read does not use an assembly ''summary_form''.'
  details:
    extension: reading-list
    to: 2.0.0
    instances:
    - instance: books
      problem:
        code: invalid_replacement
        message: Skill read does not use an assembly 'summary_form'.
        details:
          field: skills read replace
          assembly: summary_form
          used:
          - core.framing
          - core.write_note
          - read
          - summary_shape
...
```

`details.instances` называет все экземпляры, которые не могут перейти, а не только первый, и у каждого своя ошибка. Частые:

| Код проблемы | Что делать |
|---|---|
| `invalid_replacement`, `unknown_setting`, `invalid_use` | изменить или убрать местное правило в `instance.yaml` |
| `schema_validation` | состояние или настройка не подходит под контракт новой версии: исправьте через `set` или `settings` или попросите автора о переносе |
| `work_cycle` | Перенос добавил зависимость, которая замыкает круг живых работ. `problem.details.works` показывает его по звеньям. Исправьте перенос и повторите обновление |
| `code_not_approved` | разрешить новую версию |
| ошибка обработчика, например `handler_timeout` | сломан сам перенос; исправляет автор |

## Сломанные экземпляры

Экземпляр, который был [сломан](broken-instances.md) и раньше, тоже останавливает переход, если он по-прежнему сломан и с новой версией. Сломанные экземпляры других расширений не важны.

Иногда FlowKit не может сказать, какому расширению принадлежит сломанный экземпляр: его папка пропала или `instance.yaml` не YAML либо не называет никакого. Он может оказаться из тех, что должны перейти, поэтому тоже останавливает переход, и сообщение говорит, что это неизвестно. Почините такой экземпляр или отключите, затем повторите. Если `instance.yaml` всё же называет расширение, как при опечатке в имени поля, решает это имя.

## Если указан источник

До установки FlowKit сравнивает `id`, версию из `--to` и при совпадении версий сумму, которую записал проект. Расхождение даёт `source_mismatch`. Версию старше текущей принимают только с явным `--to`, иначе будет `invalid_request`. Другая копия под уже установленным номером даёт `version_conflict`. Возможны и другие [отказы установки](installing-extensions.md#отказы-install).

Если установка прошла, но переход остановился, `error.details.installation` сообщает, какая версия осталась на машине. После исправления можно повторить переход без источника, указав `--to`. Пример с ошибкой переноса есть в [сценарии обновления](../scenarios/upgrade-extension.md#обновите).

## Отказы до проверки экземпляров

| Код | Условие |
|---|---|
| `extension_not_declared` | проект не пользуется этим расширением |
| `extension_not_installed` | версия после `--to` здесь не установлена и источник не указан |
| `unknown_skill`, `invalid_replacement` и другие ошибки правил пользователя | проверьте файл из `details.source` для новой версии |
| `extension_mismatch`, `extension_integrity` | между вопросом и переходом изменилась версия проекта или файлы новой версии. Проверьте их и повторите переход |
| `invalid_version` | `--to` не версия вида `1.2.0` |
| `invalid_request` | проект берёт расширение [из его папки](../concepts/working-mode.md), у неё нет постоянной версии |
| `project_not_approved` | у проекта нет разрешения |
| `not_confirmed` | человек не набрал `yes` |

<!-- run: fails -->
```sh
flowkit upgrade reading-list --to 3.0.0
```

<!-- output -->
```
error:
  code: extension_not_installed
  message: 'reading-list@3.0.0 is not installed. A person can run: flowkit install <source>, where the source is its folder or git+<url>.'
...
```
