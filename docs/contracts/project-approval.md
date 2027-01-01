# Что разрешает человек, когда разрешает проект или путь?

Разрешение на проект позволяет агентам получать тексты, заметки, карты и состояние именно этой папки. Разрешение на путь позволяет одному проекту пользоваться одним файлом или папкой вне себя. Оба привязаны к самой папке, а не к её содержимому: правки их не отменяют, а копия их не получает.

Все шесть видов разрешений перечислены в [контракте о разрешениях](approvals.md).

## Проект

`flowkit init` создаёт проект и сразу разрешает его. Проект, пришедший откуда-то ещё, разрешают командой `flowkit allow`: перед вопросом она показывает описание, экземпляры и расширения.

FlowKit записывает настоящий путь проекта вместе с устройством и inode папки. Правки, `git pull` и новые экземпляры разрешение не отменяют. Копия, клон и рабочая копия git — другие папки, и им нужно своё разрешение. То же с другой папкой, поставленной на разрешённый путь.

<!-- setup
mkdir wiki && cd wiki && flowkit init --description "Личная вики" >/dev/null
flowkit install ~/flowkit/examples/extensions/reading-list >/dev/null
flowkit connect reading-list reading >/dev/null
-->
<!-- run -->
```sh
cp -r ../wiki ../copy && cd ../copy
flowkit status
```

<!-- output -->
```
root: /home/you/copy
approved: false
hint: 'A person must review this project and run: flowkit allow'
```

<!-- run: fails -->
```sh
flowkit open
```

<!-- output -->
```
error:
  code: project_not_approved
  message: 'A person must review this project and run: flowkit allow'
  details:
    root: /home/you/copy
```

В неразрешённом проекте любая команда, которая выдала бы его тексты, заметки, карты или состояние, отвечает `project_not_approved` и ничего не меняет. `status` отвечает тремя полями выше и ничем из проекта. `extensions` перечисляет установленное на машине и опускает поле `project`. `validate` проект вообще не нужен. Плагины сообщают новой сессии одну строку с `flowkit allow`.

Перемещённый проект теряет разрешение: путь стал другим. Та же папка, возвращённая на записанный путь, снова разрешена без вопроса.

`flowkit revoke` отзывает разрешение и не трогает файлы, поэтому `flowkit allow` возвращает проект в том же виде:

<!-- run -->
```sh
cd ../wiki
flowkit revoke
```

<!-- output -->
```
Stop giving the texts of this project to agents:
  project: /home/you/wiki

Type yes to go on: yes
root: /home/you/wiki
approved: false
changed: true
```

Отзыв того, что не было разрешено, — не ошибка: в ответе `changed: false`.

<!-- run -->
```sh
flowkit revoke | tail -1
flowkit allow
```

<!-- output -->
```
changed: false
Let agents read the texts of this project:
  project: /home/you/wiki
  description: Личная вики
  instances:
    reading (reading), reading-list@1.0.0
  extensions:
    reading-list@1.0.0 from /home/you/flowkit/examples/extensions/reading-list

Type yes to go on: yes
root: /home/you/wiki
approved: true
...
```

## Пути вне проекта

`flowkit allow-path <file or folder>` позволяет одному проекту пользоваться одним путём вне себя. Путь должен существовать, символические ссылки в нём раскрываются до записи. Разрешённая папка покрывает всё внутри, сейчас и потом. Разрешённый файл покрывает только себя и остаётся разрешённым, когда редактор его заменяет. Другому проекту с тем же путём нужно своё разрешение. Для чего такой путь годится и какие пути разрешить нельзя, сказано в заметке [о путях](paths.md).
