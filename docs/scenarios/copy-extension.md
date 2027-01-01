# Как сделать свою копию установленного расширения?

В разрешённом проекте выполните `flowkit copy-extension <extension> <folder>`. FlowKit перенесёт файлы установленной версии в новую папку внутри проекта. Правьте их там и проверяйте в другом проекте в [рабочем режиме](../concepts/working-mode.md).

## С чего начинаем

В проекте `wiki` подключён экземпляр `names` расширения `minimal@1.0.0`. Его установленная версия доступна, а папка `extensions/naming` свободна.

<!-- setup
mkdir wiki && cd wiki && flowkit init >/dev/null
cp -r ~/flowkit/examples/extensions/minimal ~/naming
flowkit install ../naming >/dev/null
flowkit connect minimal names >/dev/null
-->
<!-- run -->
```sh
flowkit copy-extension minimal@1.0.0 extensions/naming
```

<!-- output -->
```
extension: minimal@1.0.0
path: /home/you/wiki/extensions/naming
digest: <digest>
```

В папке теперь есть `extension.yaml`, файлы расширения и запись о происхождении. Если исходную папку уже удалили, команда всё равно сработает: файлы берутся из установленной копии. Исходный проект по-прежнему использует установленную версию.

<!-- run -->
```sh
cat extensions/naming/.flowkit-origin.yaml
```

<!-- output -->
```
format: 1
extension: minimal@1.0.0
kind: folder
source: /home/you/naming
digest: <digest>
```

## Проверка правок

Создайте пробный проект и подключите копию как рабочую папку. Для пробного проекта она лежит снаружи, поэтому человек сначала разрешает этот путь.

<!-- run -->
```sh
mkdir trial && cd trial && flowkit init >/dev/null
flowkit allow-path ../extensions/naming >/dev/null
flowkit connect ../extensions/naming names
```

<!-- output -->
```
address: names
path: names
extension: minimal@1.0.0
reconnected: false
working: true
...
```

`working: true` означает, что экземпляр в пробном проекте читает файлы прямо из копии. Если расширение содержит код, человек отдельно [разрешает его запуск именно из этой папки](../contracts/code-approval.md). Для перехода на копию в исходном проекте нужно поменять [объявление расширения в `flowkit.yaml`](../contracts/flowkit-yaml-extensions.md). Последующие изменения автора вливаются в копию вручную.

## Если такая папка уже есть

Повтор команды в исходном проекте отклоняется. Выберите новое имя или продолжайте работу с предыдущей копией.

<!-- run: fails -->
```sh
cd ..
flowkit copy-extension minimal@1.0.0 extensions/naming
```

<!-- output -->
```
error:
  code: already_exists
  message: 'Choose a new folder: /home/you/wiki/extensions/naming already exists.'
  details:
    path: /home/you/wiki/extensions/naming
```

Остальные отказы перечислены в [контракте копирования](../contracts/copying-extensions.md).
