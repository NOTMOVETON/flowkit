# Почему экземпляр сломан и как его починить?

Причину с кодом показывают `flowkit status` и любая команда к экземпляру, а сообщение обычно говорит, что сделать. Чаще всего это ошибка в `instance.yaml`, отсутствующее расширение, пропавшая папка или незаконченное слияние в git. Что при этом продолжает работать, описано в [сломанном экземпляре](broken-instances.md). Всё, что не принимается в самом файле, перечислено в [отказах instance.yaml](instance-errors.md).

## Причины

| Код | Почему | Как чинить |
|---|---|---|
| `extension_not_installed` | На машине нет объявленной версии | человек выполняет команду из сообщения: `flowkit sync`, если проект записал источник, иначе `flowkit install <source>` |
| `extension_not_declared` | `flowkit.yaml` не называет расширение экземпляра | верните объявление или отключите и подключите заново |
| `extension_mismatch` | В рабочей папке, которую называет проект, теперь расширение с другим `id` | исправьте путь или `id` |
| `extension_integrity` | В установленной копии что-то постороннее | установите расширение заново из источника |
| `core_incompatible` | Расширению нужна другая версия Core | поставьте другую версию расширения или обновите FlowKit |
| `invalid_yaml`, `invalid_fields`, `invalid_instance` | `instance.yaml` не читается, или поле незнакомое либо неверной формы | исправьте файл |
| `invalid_replacement`, `invalid_use`, `unknown_setting`, `schema_validation` | Местное правило или настройка не подходят расширению | исправьте файл: [местные правила](local-rules.md) |
| `missing_file` | Названного в `instance.yaml` файла нет, или пропала папка экземпляра | верните файл; про папку — ниже |
| `path_not_approved`, `invalid_path` | Настроенный путь ведёт наружу или в запретное место: [пути](paths.md) | человек разрешает путь, или исправьте его |
| `invalid_location` | Состояние или архив лежат в месте другого экземпляра. Отключается тот, кто залез | выберите другие `places` |
| `unresolved_merge` | В `instance.yaml`, карте или файле состояния остались отметки конфликта git | команды есть в сообщении: [отметки конфликта](merge-marks.md) |

Если расширение берётся прямо из своей папки, ошибка в этой папке отключает все его экземпляры с этой самой ошибкой. Расширение в разработке может остановить свои экземпляры, но не чужие.

## Папка пропала

Переименованная, перемещённая или удалённая без FlowKit папка оставляет в `flowkit.yaml` запись, ведущую в никуда. Тогда FlowKit ищет в проекте неподключённую папку с `instance.yaml`. Если находит ту, что может быть пропавшей, в сообщении есть команды для неё:

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect core robotics >/dev/null
flowkit connect reading-list robotics/reading >/dev/null
-->

<!-- run -->
```sh
mkdir archive
mv robotics/reading archive/reading
flowkit status
```

<!-- output -->
```
...
broken:
- address: robotics.reading
  path: robotics/reading
  extension: null
  reason:
    code: missing_file
    message: 'robotics/reading has no instance.yaml. The folder seems to have moved to archive/reading. Tell FlowKit with: flowkit disconnect robotics.reading && flowkit connect reading-list@1.0.0 archive/reading'
...
```

Это догадка: проект не записывает, какое расширение было у пропавшей папки. Сам FlowKit ничего не меняет.

- Сначала идёт папка с тем же именем.
- Называются не больше пяти папок.
- Поиск останавливается после 20 000 папок. Папки с точкой в начале имени и `node_modules` пропускаются.

Если ничего не нашлось, сообщение говорит, что папку удалили или переместили, и называет один `disconnect`:

<!-- run -->
```sh
rm -r archive
flowkit status
```

<!-- output -->
```
...
    message: 'robotics/reading has no instance.yaml: the folder was deleted or moved. Restore it, or remove the instance with: flowkit disconnect robotics.reading'
...
```

Пока такая запись остаётся, не читается и карта этого экземпляра. Из-за этого [`relink`](relink.md) отказывает с `missing_file`, а [файлы, перенесённые между экземплярами](crossed-files.md), сами не узнаются во всём проекте.
