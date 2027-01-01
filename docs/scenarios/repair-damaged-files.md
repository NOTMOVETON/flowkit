# Что делать, если повреждён файл самого FlowKit?

Карту с метками конфликта git `status` покажет: экземпляр отключён с `unresolved_merge`, и сообщение говорит, как завершить слияние. Другая порча карты или файла состояния экземпляр не отключает: `status` называет такой файл под `damaged`. Нечитаемый `flowkit.yaml` останавливает все команды. Исправляют строку, которую называет сообщение, или возвращают файл из git.

Вы владелец проекта `~/wiki` с экземпляром `robotics`. Что-то из его файлов повреждено.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
printf '# Обзор DDS\n\nDDS передаёт сообщения без брокера.\n' > robotics/dds.md
flowkit register robotics dds.md
-->

## Когда git оставил конфликт

Карта или файл состояния с метками конфликта отключают свой экземпляр:

<!-- run -->
```sh
cp robotics/map.yaml ~/map.bak
sed -i 's/^files:/<<<<<<< HEAD\nfiles:\n=======\nfiles:\n>>>>>>> other/' robotics/map.yaml
flowkit status
cp ~/map.bak robotics/map.yaml
```

<!-- output -->
```
...
- address: robotics
  path: robotics
  extension: core
  reason:
    code: unresolved_merge
    message: 'Unresolved git merge in robotics/map.yaml. In the project folder either run flowkit setup-git and then: git checkout --merge -- robotics/map.yaml. Or write the three versions (git show :1:./robotics/map.yaml, :2: and :3:; without the first, an empty file) into files of the project, run flowkit merge-file <base> <ours> <theirs> robotics/map.yaml and put the result in its place. If the marks are committed already, keep what is right in the file and delete the lines with the marks.'
...
```

Пройдите одним из путей из сообщения. Если в каждом клоне один раз выполнить `flowkit setup-git`, большинство таких конфликтов не возникнет. `flowkit.yaml` и `instance.yaml` FlowKit не сливает, и сообщение так и говорит: откройте файл, оставьте верное, удалите метки и сделайте `git add`. [Как FlowKit сливает](../contracts/merge-marks.md).

## Когда повреждена карта или файл состояния

Другая ошибка в карте или файле состояния, не метки конфликта, экземпляр не отключает. `status` называет его работающим, а файл — под `damaged`:

<!-- run -->
```sh
echo 'extra: 1' >> robotics/map.yaml
flowkit status
cp ~/map.bak robotics/map.yaml
```

<!-- output -->
```
...
broken: []
extensions: []
damaged:
- address: robotics
  code: invalid_map
  message: 'robotics/map.yaml: Invalid fields in the map: unknown extra.'
...
```

Сообщение называет файл и ошибку. Повреждённая карта мешает командам над заметками экземпляра, а повреждённый файл состояния — командам над той частью состояния, которую он хранит. Если не читается файл работ, `flowkit open <address>` пишет «Not available» в разделе работ. Исправьте названное место или верните файл из git. [Что работает и без файла](../contracts/project-errors.md).

## Когда встаёт весь проект

Нечитаемый `flowkit.yaml` останавливает любую команду: без него нет и проекта:

<!-- run: fails -->
```sh
cp flowkit.yaml ~/flowkit.bak
printf 'extensions: [\n' >> flowkit.yaml
flowkit status
```

<!-- output -->
```
error:
  code: invalid_yaml
...
  details:
    source: flowkit.yaml
```

Исправьте строку, которую называет сообщение, или верните файл из git.

## Что потеряется, если удалить .flowkit

В `.flowkit/` проекта лежит то, что помнит только эта машина. Папку можно удалить, чтобы избавиться от повреждённой базы, и вот чего это стоит:

| Остаётся | Пропадает вместе с `.flowkit/` |
|---|---|
| заметки, карты, состояние, правила | что получила каждая сессия: все тексты придут снова, а первая перезапись заполненного поля один раз получит отказ `field_changed` |
| разрешения и право пользоваться секретами: они в вашей личной папке | поручения, уведомления и то, за чем следят сессии |
| | копии для `revert`, пока следующая проверка не сделает новые для неизменённых заметок |
| | поисковый индекс: он построится заново |
| | сведения о запущенных программах, поэтому повторный запуск не получит отказа |
| | сохранённые квитанции для `--request-id`, поэтому повторный вызов выполнится ещё раз |

Не удаляйте папку, пока идёт сессия. Заметку, отредактированную до следующего `flowkit check`, после этого уже не откатить:

<!-- run: fails -->
```sh
cp ~/flowkit.bak flowkit.yaml
printf '\nЕщё строка.\n' >> robotics/dds.md
rm -r .flowkit
flowkit revert robotics dds
```

<!-- output -->
```
error:
  code: no_shadow
  message: This machine has no copy of the registered text of dds.md. Look in git, or accept the current text.
...
```
